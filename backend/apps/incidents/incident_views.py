from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.generics import GenericAPIView, ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import User
from apps.realtime.broadcast import broadcast

from .incident_serializers import (
    ConfirmationSerializer,
    IncidentEventSerializer,
    IncidentSerializer,
    incidents_with_confirmations,
)
from .models import Confirmation, Incident, IncidentEvent, OutageType
from .views import ReportPagination, blocked_response, error_response

# Statuts des incidents actifs
ACTIVE_STATUSES = [
    Incident.Status.REPORTED,
    Incident.Status.CONFIRMED,
    Incident.Status.IN_PROGRESS,
]


# Validation des filtres de recherche
class IncidentFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=Incident.Status.choices,
        required=False,
    )

    type = serializers.ChoiceField(
        choices=OutageType.choices,
        required=False,
    )

    neighborhood = serializers.IntegerField(
        required=False,
        min_value=1,
    )

    active = serializers.BooleanField(
        required=False,
    )


# Route 23 : liste des incidents
@extend_schema(parameters=[IncidentFilterSerializer])
class IncidentListView(ListAPIView):
    serializer_class = IncidentSerializer
    permission_classes = [AllowAny]
    pagination_class = ReportPagination

    def get_queryset(self):
        queryset = incidents_with_confirmations(self.request.user)

        filters = IncidentFilterSerializer(data=self.request.query_params.dict())

        filters.is_valid(raise_exception=True)

        data = filters.validated_data

        # Filtrer par statut
        if "status" in data:
            queryset = queryset.filter(status=data["status"])

        # Filtrer par type
        if "type" in data:
            queryset = queryset.filter(type=data["type"])

        # Filtrer par quartier
        if "neighborhood" in data:
            queryset = queryset.filter(neighborhood_id=data["neighborhood"])

        # Filtrer uniquement si active est demandé
        if "active" in self.request.query_params:
            if data["active"]:
                queryset = queryset.filter(status__in=ACTIVE_STATUSES)
            else:
                queryset = queryset.exclude(status__in=ACTIVE_STATUSES)

        return queryset


# Route 24 : détail d'un incident
class IncidentDetailView(RetrieveAPIView):
    serializer_class = IncidentSerializer
    permission_classes = [AllowAny]
    lookup_url_kwarg = "id"

    def get_queryset(self):
        return incidents_with_confirmations(self.request.user)


# Route 25 : historique d'un incident
class IncidentEventListView(ListAPIView):
    queryset = IncidentEvent.objects.none()  # pour Swagger
    serializer_class = IncidentEventSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        incident = get_object_or_404(
            Incident,
            pk=self.kwargs["id"],
        )

        return IncidentEvent.objects.filter(incident=incident).order_by("created_at", "id")


# Calculer le nombre de personnes différentes
def count_participants(incident):
    report_users = (
        incident.reports.exclude(status="rejected")
        .order_by()
        .values_list(
            "user_id",
            flat=True,
        )
    )

    confirmation_users = (
        incident.confirmations.filter(kind=Confirmation.Kind.STILL_OUT)
        .order_by()
        .values_list(
            "user_id",
            flat=True,
        )
    )

    return report_users.union(confirmation_users).count()


# Calculer la gravité de l'incident
def calculate_severity(participants):
    if participants >= 10:
        return Incident.Severity.HIGH

    if participants >= 5:
        return Incident.Severity.MEDIUM

    return Incident.Severity.LOW


# Effectuer un changement de statut automatique
def change_incident_status(incident, new_status, note):
    old_status = incident.status

    if not incident.can_transition_to(new_status):
        return False

    incident.status = new_status

    if new_status == Incident.Status.RESOLVED:
        incident.resolved_at = timezone.now()

    incident.save(update_fields=["status", "resolved_at"])

    IncidentEvent.objects.create(
        incident=incident,
        actor=None,
        from_status=old_status,
        to_status=new_status,
        note=note,
    )

    return True


# Vérifier les confirmations automatiques
def update_incident_after_confirmation(incident, kind):
    participants = count_participants(incident)

    severity = calculate_severity(participants)

    if incident.severity != severity:
        incident.severity = severity
        incident.save(update_fields=["severity"])

    confirmation_threshold = getattr(
        settings,
        "INCIDENT_CONFIRMATION_THRESHOLD",
        3,
    )

    restoration_threshold = getattr(
        settings,
        "INCIDENT_RESTORATION_THRESHOLD",
        3,
    )

    # Confirmation automatique
    if incident.status == Incident.Status.REPORTED and participants >= confirmation_threshold:
        change_incident_status(
            incident,
            Incident.Status.CONFIRMED,
            "Confirmation automatique par les citoyens.",
        )

    # Vérifier le rétablissement du service
    if kind == Confirmation.Kind.RESTORED and incident.status in [
        Incident.Status.CONFIRMED,
        Incident.Status.IN_PROGRESS,
    ]:
        last_still_out = incident.confirmations.filter(kind=Confirmation.Kind.STILL_OUT).aggregate(
            latest=Max("created_at")
        )["latest"]

        restored = incident.confirmations.filter(kind=Confirmation.Kind.RESTORED)

        if last_still_out is not None:
            restored = restored.filter(created_at__gt=last_still_out)

        restored_count = restored.values("user_id").distinct().count()

        if restored_count >= restoration_threshold:
            change_incident_status(
                incident,
                Incident.Status.RESOLVED,
                "Rétablissement confirmé par les citoyens.",
            )


# Route 26 : Moi aussi / C'est revenu
class IncidentConfirmationView(GenericAPIView):
    serializer_class = ConfirmationSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={201: IncidentSerializer})
    @transaction.atomic
    def post(self, request, id):
        user = request.user

        # Vérifier le compte
        if user.is_blocked:
            return blocked_response()

        if not user.is_active or user.role != User.Role.CITIZEN:
            return error_response(
                "forbidden",
                "Accès réservé aux citoyens.",
                status.HTTP_403_FORBIDDEN,
            )

        # Valider les données
        serializer = self.get_serializer(data=request.data)

        serializer.is_valid(raise_exception=True)

        kind = serializer.validated_data["kind"]

        # Verrouiller l'incident pendant la modification
        incident = get_object_or_404(
            Incident.objects.select_for_update(),
            pk=id,
        )

        # Refuser les incidents fermés
        if incident.status not in ACTIVE_STATUSES:
            return error_response(
                "invalid_transition",
                "Cet incident est déjà fermé.",
                status.HTTP_409_CONFLICT,
            )

        # Empêcher les confirmations en double
        _, created = Confirmation.objects.get_or_create(
            incident=incident,
            user=user,
            kind=kind,
        )

        if not created:
            return error_response(
                "duplicate",
                "Vous avez déjà effectué cette confirmation.",
                status.HTTP_409_CONFLICT,
            )

        # Actualiser le statut et la gravité
        update_incident_after_confirmation(
            incident,
            kind,
        )

        # Recharger l'incident avec ses compteurs
        updated_incident = incidents_with_confirmations(user).get(pk=incident.pk)

        # Préparer le message temps réel
        event = "incident.resolved" if updated_incident.status == Incident.Status.RESOLVED else "incident.updated"

        event_data = {
            "id": updated_incident.id,
            "status": updated_incident.status,
            "reports_count": updated_incident.reports_count,
            "still_out_count": updated_incident.still_out_count,
            "restored_count": updated_incident.restored_count,
            "severity": updated_incident.severity,
            "center": {
                "lat": updated_incident.center.y,
                "lng": updated_incident.center.x,
            },
        }

        # Envoyer après validation de la transaction
        transaction.on_commit(
            lambda: broadcast(event, event_data),
            robust=True,
        )

        result = IncidentSerializer(
            updated_incident,
            context={"request": request},
        )

        return Response(
            result.data,
            status=status.HTTP_201_CREATED,
        )
