from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.generics import GenericAPIView, ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import User

from .models import Report
from .serializers import ReportCreatedSerializer, ReportCreateSerializer, ReportSerializer


def error_response(code, message, http_status, fields=None):
    return Response(
        {
            "error": {
                "code": code,
                "message": message,
                "fields": fields or {},
            }
        },
        status=http_status,
    )


def blocked_response():
    return error_response(
        "account_blocked",
        "Votre compte est bloqué.",
        status.HTTP_403_FORBIDDEN,
    )


def report_response(report, http_status):
    incident = report.incident

    return Response(
        {
            "report": {
                "id": report.pk,
                "client_id": str(report.client_id),
                "status": report.status,
                "incident_id": report.incident_id,
            },
            "incident": (
                {
                    "id": incident.pk,
                    "status": incident.status,
                    "reports_count": incident.reports_count,
                }
                if incident
                else None
            ),
        },
        status=http_status,
    )


# Route 20 : créer un signalement
class ReportCreateView(GenericAPIView):
    serializer_class = ReportCreateSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={201: ReportCreatedSerializer, 200: ReportCreatedSerializer})
    @transaction.atomic
    def post(self, request):
        user = User.objects.select_for_update().get(pk=request.user.pk)

        if user.is_blocked:
            return blocked_response()

        if not user.is_active or user.role != User.Role.CITIZEN:
            return error_response(
                "forbidden",
                "Accès réservé aux citoyens.",
                status.HTTP_403_FORBIDDEN,
            )

        if not hasattr(request.data, "get"):
            return error_response(
                "validation_error",
                "Objet attendu.",
                400,
                {"non_field_errors": ["Objet attendu."]},
            )

        # Vérifier le client_id
        try:
            client_id = serializers.UUIDField().run_validation(request.data.get("client_id"))
        except serializers.ValidationError as exc:
            return error_response(
                "validation_error",
                "Identifiant invalide.",
                status.HTTP_400_BAD_REQUEST,
                {"client_id": exc.detail},
            )

        # Éviter les doublons
        existing_report = Report.objects.filter(
            client_id=client_id,
            user=user,
        ).first()

        if existing_report:
            return report_response(existing_report, status.HTTP_200_OK)

        # Limiter à 5 signalements par heure
        one_hour_ago = timezone.now() - timedelta(hours=1)

        reports_count = Report.objects.filter(
            user=user,
            created_at__gte=one_hour_ago,
        ).count()

        if reports_count >= 5:
            return error_response(
                "rate_limited",
                "Maximum 5 signalements par heure.",
                status.HTTP_429_TOO_MANY_REQUESTS,
            )

        # Validation des données
        serializer = self.get_serializer(data=request.data)

        if not serializer.is_valid():
            return error_response(
                "validation_error",
                "Données invalides.",
                status.HTTP_400_BAD_REQUEST,
                serializer.errors,
            )

        data = dict(serializer.validated_data)
        data.pop("client_id")

        # Enregistrement du signalement
        report, created = Report.objects.get_or_create(
            client_id=client_id,
            defaults={"user": user, **data},
        )

        if report.user_id != user.pk:
            return error_response(
                "duplicate",
                "Identifiant déjà utilisé.",
                status.HTTP_409_CONFLICT,
            )

        if not created:
            return report_response(report, status.HTTP_200_OK)

        # Correction des dates futures
        if report.reported_at > report.created_at:
            report.reported_at = report.created_at
            report.save(update_fields=["reported_at"])

        # Import ici : grouping utilise incident_views, qui importe ce fichier
        from .grouping import attach_report

        attach_report(report)

        return report_response(report, status.HTTP_201_CREATED)


class ReportPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


# Route 21 : consulter mes signalements
class MyReportsView(ListAPIView):
    queryset = Report.objects.none()  # pour Swagger
    serializer_class = ReportSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = ReportPagination

    def get_queryset(self):
        return (
            Report.objects.filter(user=self.request.user).select_related("neighborhood").order_by("-created_at", "-id")
        )

    def list(self, request, *args, **kwargs):
        if request.user.is_blocked:
            return blocked_response()

        return super().list(request, *args, **kwargs)


# Route 22 : détail d'un signalement
class ReportDetailView(GenericAPIView):
    serializer_class = ReportSerializer
    permission_classes = [IsAuthenticated]

    def get(self, request, id):
        user = request.user

        if user.is_blocked:
            return blocked_response()

        report = Report.objects.select_related("neighborhood").filter(pk=id).first()

        if report is None:
            return error_response(
                "not_found",
                "Signalement introuvable.",
                status.HTTP_404_NOT_FOUND,
            )

        is_owner = report.user_id == user.pk

        is_authorized = user.role in [
            User.Role.MODERATOR,
            User.Role.ADMIN,
        ]

        if not is_owner and not is_authorized:
            return error_response(
                "forbidden",
                "Accès interdit à ce signalement.",
                status.HTTP_403_FORBIDDEN,
            )

        serializer = self.get_serializer(report)

        return Response(serializer.data, status=status.HTTP_200_OK)
