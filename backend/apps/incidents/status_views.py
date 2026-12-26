from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import User
from apps.realtime.broadcast import broadcast

from .incident_serializers import IncidentSerializer, incidents_with_confirmations
from .models import Incident, IncidentEvent, Operator, OutageType
from .views import blocked_response, error_response


class IncidentStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=Incident.Status.choices,
    )

    note = serializers.CharField(
        max_length=280,
        required=False,
        allow_blank=True,
        default="",
    )


def can_manage_incident(user, incident, new_status):
    if user.role == User.Role.ADMIN:
        return True

    if user.role == User.Role.MODERATOR:
        return new_status == Incident.Status.REJECTED

    if user.role == User.Role.AGENT:
        operators = {
            OutageType.POWER: Operator.SOMELEC,
            OutageType.WATER: Operator.SNDE,
        }

        return user.operator == operators[incident.type] and new_status != Incident.Status.REJECTED

    return False


def broadcast_status_change(incident):
    if incident.status in [
        Incident.Status.RESOLVED,
        Incident.Status.REJECTED,
    ]:
        event = "incident.resolved"
    else:
        event = "incident.updated"

    data = {
        "id": incident.id,
        "status": incident.status,
        "reports_count": incident.reports_count,
        "still_out_count": incident.still_out_count,
        "restored_count": incident.restored_count,
        "severity": incident.severity,
        "center": {
            "lat": incident.center.y,
            "lng": incident.center.x,
        },
    }

    transaction.on_commit(
        lambda: broadcast(event, data),
        robust=True,
    )


# Route 27 - Changer le statut d'un incident
class IncidentStatusView(GenericAPIView):
    serializer_class = IncidentStatusSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Changer le statut d'un incident",
        request=IncidentStatusSerializer,
        responses={200: IncidentSerializer},
    )
    @transaction.atomic
    def patch(self, request, id):
        user = request.user

        # Vérifier le compte
        if user.is_blocked:
            return blocked_response()

        if not user.is_active or user.role not in [
            User.Role.AGENT,
            User.Role.MODERATOR,
            User.Role.ADMIN,
        ]:
            return error_response(
                "forbidden",
                "Vous ne pouvez pas modifier cet incident.",
                status.HTTP_403_FORBIDDEN,
            )

        # Valider les données
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_status = serializer.validated_data["status"]
        note = serializer.validated_data["note"]

        # Verrouiller l'incident pendant la modification
        incident = get_object_or_404(
            Incident.objects.select_for_update(),
            pk=id,
        )

        # Vérifier le rôle et l'opérateur
        if not can_manage_incident(user, incident, new_status):
            return error_response(
                "forbidden",
                "Vous n'avez pas les permissions nécessaires.",
                status.HTTP_403_FORBIDDEN,
            )

        old_status = incident.status

        # Vérifier le cycle de vie du modèle
        if not incident.can_transition_to(new_status):
            return error_response(
                "invalid_transition",
                "Cette transition de statut est interdite.",
                status.HTTP_409_CONFLICT,
            )

        # Ces transitions sont réservées au mécanisme automatique
        automatic_transitions = {
            (Incident.Status.REPORTED, Incident.Status.CONFIRMED),
            (Incident.Status.CONFIRMED, Incident.Status.RESOLVED),
        }

        if (old_status, new_status) in automatic_transitions:
            return error_response(
                "invalid_transition",
                "Cette transition est automatique.",
                status.HTTP_409_CONFLICT,
            )

        # Modifier le statut
        incident.status = new_status

        # Enregistrer l'agent responsable
        if new_status == Incident.Status.IN_PROGRESS and user.role == User.Role.AGENT:
            incident.assigned_agent = user

        # Enregistrer la date de résolution
        if new_status == Incident.Status.RESOLVED:
            incident.resolved_at = timezone.now()

        incident.save(
            update_fields=[
                "status",
                "assigned_agent",
                "resolved_at",
            ]
        )

        # Enregistrer l'historique
        IncidentEvent.objects.create(
            incident=incident,
            actor=user,
            from_status=old_status,
            to_status=new_status,
            note=note,
        )

        # Récupérer l'incident avec ses compteurs
        updated_incident = incidents_with_confirmations(user).get(
            pk=incident.pk,
        )

        # Actualiser la carte en temps réel
        broadcast_status_change(updated_incident)

        # Retourner l'incident mis à jour
        result = IncidentSerializer(
            updated_incident,
            context={"request": request},
        )

        return Response(
            result.data,
            status=status.HTTP_200_OK,
        )
