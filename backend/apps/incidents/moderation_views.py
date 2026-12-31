from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import GenericAPIView, ListAPIView
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.permissions import IsModeratorOrAdmin

from .grouping import broadcast_incident, refresh_from_reports
from .incident_views import calculate_severity, count_participants
from .models import Incident, Report
from .moderation_serializers import (
    ModerationBlockedUserSerializer,
    ModerationReasonSerializer,
    ModerationReportFilterSerializer,
    ModerationReportSerializer,
)
from .views import ReportPagination, error_response

# Seuil fixé par le contrat API v1.1.1
SUSPECT_THRESHOLD = Decimal("0.50")


# Diminuer la fiabilité sans descendre sous zéro
def decrease_reliability(user):
    penalty = Decimal(str(settings.REPORT_REJECTION_PENALTY))

    if not Decimal("0") < penalty <= Decimal("1"):
        raise ValueError("La pénalité de fiabilité doit être comprise entre 0 exclu et 1.")

    user.reliability = max(
        Decimal("0.00"),
        user.reliability - penalty,
    )

    user.save(update_fields=["reliability"])


# Actualiser un incident après le rejet d'un signalement
def refresh_incident_after_rejection(incident):
    remaining_reports = incident.reports.exclude(
        status=Report.Status.REJECTED,
    )

    if remaining_reports.exists():
        refresh_from_reports(incident)
    else:
        # Aucun signalement valide restant
        incident.reports_count = 0
        incident.save(update_fields=["reports_count"])

    # Recalculer la gravité
    participants = count_participants(incident)
    severity = calculate_severity(participants)

    if incident.severity != severity:
        incident.severity = severity
        incident.save(update_fields=["severity"])

    # Actualiser la carte en temps réel
    event = (
        "incident.resolved"
        if incident.status
        in [
            Incident.Status.RESOLVED,
            Incident.Status.REJECTED,
        ]
        else "incident.updated"
    )

    broadcast_incident(event, incident)


# Route 33 - Liste des signalements à modérer
class ModerationReportListView(ListAPIView):
    serializer_class = ModerationReportSerializer
    permission_classes = [IsModeratorOrAdmin]
    pagination_class = ReportPagination
    queryset = Report.objects.none()

    @extend_schema(
        summary="Consulter les signalements à modérer",
        parameters=[ModerationReportFilterSerializer],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Report.objects.none()

        # Valider les filtres
        filters = ModerationReportFilterSerializer(
            data=self.request.query_params.dict(),
        )

        filters.is_valid(raise_exception=True)

        data = filters.validated_data

        # Récupérer les signalements avec leurs auteurs
        queryset = Report.objects.select_related(
            "user",
            "neighborhood",
        ).order_by("-created_at", "-id")

        # Filtrer par statut
        if "status" in data:
            queryset = queryset.filter(
                status=data["status"],
            )

        # Filtrer selon le score de fiabilité
        if "suspect" in data:
            if data["suspect"]:
                queryset = queryset.filter(
                    user__reliability__lt=SUSPECT_THRESHOLD,
                )
            else:
                queryset = queryset.filter(
                    user__reliability__gte=SUSPECT_THRESHOLD,
                )

        return queryset


# Route 34 - Rejeter un signalement
class ModerationReportRejectView(GenericAPIView):
    serializer_class = ModerationReasonSerializer
    permission_classes = [IsModeratorOrAdmin]

    @extend_schema(
        summary="Rejeter un signalement",
        request=ModerationReasonSerializer,
        responses={200: ModerationReportSerializer},
    )
    @transaction.atomic
    def post(self, request, id):
        # Validation du motif
        serializer = self.get_serializer(data=request.data)

        serializer.is_valid(raise_exception=True)

        reason = serializer.validated_data["reason"]

        # Verrouiller le signalement
        report = get_object_or_404(
            Report.objects.select_for_update(),
            pk=id,
        )

        # Empêcher une double pénalité
        if report.status == Report.Status.REJECTED:
            return error_response(
                "invalid_transition",
                "Ce signalement est déjà rejeté.",
                status.HTTP_409_CONFLICT,
            )

        # Verrouiller le compte de l'auteur
        author = get_object_or_404(
            User.objects.select_for_update(),
            pk=report.user_id,
        )

        # Vérifier si le signalement est rattaché à un incident
        incident = None

        if report.incident_id is not None:
            incident = Incident.objects.select_for_update().get(
                pk=report.incident_id,
            )

        # Enregistrer le rejet et son motif
        report.status = Report.Status.REJECTED
        report.rejection_reason = reason

        report.save(
            update_fields=[
                "status",
                "rejection_reason",
            ]
        )

        # Diminuer la fiabilité de l'auteur
        decrease_reliability(author)

        # Actualiser les compteurs de l'incident
        if incident is not None:
            refresh_incident_after_rejection(incident)

        # Recharger le signalement avec la nouvelle fiabilité
        updated_report = Report.objects.select_related(
            "user",
            "neighborhood",
        ).get(pk=report.pk)

        # Réponse conforme au contrat API v1.1.1
        result = ModerationReportSerializer(
            updated_report,
            context={"request": request},
        )

        return Response(
            result.data,
            status=status.HTTP_200_OK,
        )


# Route 35 - Bloquer un utilisateur
class ModerationUserBlockView(GenericAPIView):
    serializer_class = ModerationReasonSerializer
    permission_classes = [IsModeratorOrAdmin]

    @extend_schema(
        summary="Bloquer un utilisateur",
        request=ModerationReasonSerializer,
        responses={200: ModerationBlockedUserSerializer},
    )
    @transaction.atomic
    def post(self, request, id):
        # Validation du motif
        serializer = self.get_serializer(data=request.data)

        serializer.is_valid(raise_exception=True)

        reason = serializer.validated_data["reason"]

        # Verrouiller le compte à bloquer
        user = get_object_or_404(
            User.objects.select_for_update(),
            pk=id,
        )

        # Empêcher l'auto-blocage
        if user.pk == request.user.pk:
            return error_response(
                "forbidden",
                "Vous ne pouvez pas bloquer votre propre compte.",
                status.HTTP_403_FORBIDDEN,
            )

        # Protéger les comptes administrateurs
        if user.role == User.Role.ADMIN or user.is_superuser:
            return error_response(
                "forbidden",
                "Ce compte administrateur est protégé.",
                status.HTTP_403_FORBIDDEN,
            )

        # Empêcher un modérateur de bloquer un autre modérateur
        if request.user.role == User.Role.MODERATOR and user.role == User.Role.MODERATOR:
            return error_response(
                "forbidden",
                "Vous ne pouvez pas bloquer un autre modérateur.",
                status.HTTP_403_FORBIDDEN,
            )

        # Enregistrer le blocage et conserver le motif initial
        if not user.is_blocked:
            user.is_blocked = True
            user.blocked_reason = reason

            user.save(
                update_fields=[
                    "is_blocked",
                    "blocked_reason",
                ]
            )

        # Retourner uniquement les informations autorisées
        result = ModerationBlockedUserSerializer(user)

        return Response(
            result.data,
            status=status.HTTP_200_OK,
        )
