from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.permissions import IsAgentOrAdmin
from config.exceptions import InvalidTransition
from config.pagination import StandardPagination

from .models import ScheduledOutage
from .scheduled_serializers import (
    ScheduledOutageFilterSerializer,
    ScheduledOutageSerializer,
    ScheduledOutageWriteSerializer,
)


class NotificationServiceUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Le service de notifications est indisponible."
    default_code = "notification_service_unavailable"


# Intégration avec le travail d'Oussama - PR 98
def notify_scheduled_outage(kind, outage):
    try:
        from apps.notifications.tasks import notify
    except ModuleNotFoundError as exc:
        if exc.name != "apps.notifications.tasks":
            raise

        raise NotificationServiceUnavailable() from exc

    notify(
        kind,
        scheduled_outage=outage,
    )


# Vérifier les droits de modification et d'annulation
def check_outage_permission(user, outage):
    if user.role == User.Role.ADMIN:
        return

    if user.role != User.Role.AGENT or outage.created_by_id != user.pk or user.operator != outage.operator:
        raise PermissionDenied("Vous ne pouvez pas modifier cette coupure programmée.")


# Préparer une réponse conforme au contrat API
def serialize_outage(outage, request):
    return ScheduledOutageSerializer(
        outage,
        context={"request": request},
    ).data


# Routes 28 et 30 - Liste et création
class ScheduledOutageListCreateView(GenericAPIView):
    serializer_class = ScheduledOutageSerializer
    pagination_class = StandardPagination

    def get_permissions(self):
        if self.request.method in ["GET", "HEAD", "OPTIONS"]:
            return [AllowAny()]

        return [IsAgentOrAdmin()]

    @extend_schema(
        summary="Liste des coupures programmées",
        parameters=[ScheduledOutageFilterSerializer],
        responses={200: ScheduledOutageSerializer(many=True)},
    )
    def get(self, request):
        filters = ScheduledOutageFilterSerializer(data=request.query_params.dict())

        filters.is_valid(raise_exception=True)

        data = filters.validated_data

        queryset = ScheduledOutage.objects.prefetch_related("neighborhoods").order_by("start_at", "id")

        # Filtrer par type
        if "type" in data:
            queryset = queryset.filter(type=data["type"])

        # Filtrer par quartier
        if "neighborhood" in data:
            queryset = queryset.filter(neighborhoods__id=data["neighborhood"])

        # Filtrer les coupures qui chevauchent la période
        if "from" in data:
            queryset = queryset.filter(end_at__date__gte=data["from"])

        if "to" in data:
            queryset = queryset.filter(start_at__date__lte=data["to"])

        page = self.paginate_queryset(queryset.distinct())
        serializer = self.get_serializer(page, many=True)

        return self.get_paginated_response(serializer.data)

    @extend_schema(
        summary="Créer une coupure programmée",
        request=ScheduledOutageWriteSerializer,
        responses={201: ScheduledOutageSerializer},
    )
    @transaction.atomic
    def post(self, request):
        serializer = ScheduledOutageWriteSerializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        outage = serializer.save()

        # Prévenir les abonnés après association des quartiers
        notify_scheduled_outage(
            "scheduled_published",
            outage,
        )

        return Response(
            serialize_outage(outage, request),
            status=status.HTTP_201_CREATED,
        )


# Routes 29 et 31 - Détail et modification
class ScheduledOutageDetailView(GenericAPIView):
    serializer_class = ScheduledOutageSerializer

    def get_permissions(self):
        if self.request.method in ["GET", "HEAD", "OPTIONS"]:
            return [AllowAny()]

        return [IsAgentOrAdmin()]

    @extend_schema(
        summary="Détail d'une coupure programmée",
        responses={200: ScheduledOutageSerializer},
    )
    def get(self, request, id):
        outage = get_object_or_404(
            ScheduledOutage.objects.prefetch_related("neighborhoods"),
            pk=id,
        )

        return Response(
            serialize_outage(outage, request),
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        summary="Modifier une coupure programmée",
        request=ScheduledOutageWriteSerializer,
        responses={200: ScheduledOutageSerializer},
    )
    @transaction.atomic
    def patch(self, request, id):
        outage = get_object_or_404(
            ScheduledOutage.objects.select_for_update(),
            pk=id,
        )

        check_outage_permission(request.user, outage)

        # Les abonnés ont déjà reçu l'annulation
        if outage.is_cancelled:
            raise InvalidTransition("Une coupure annulée ne peut plus être modifiée.")

        serializer = ScheduledOutageWriteSerializer(
            outage,
            data=request.data,
            partial=True,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        outage = serializer.save()

        return Response(
            serialize_outage(outage, request),
            status=status.HTTP_200_OK,
        )


# Route 32 - Annulation d'une coupure programmée
class ScheduledOutageCancelView(GenericAPIView):
    serializer_class = ScheduledOutageSerializer
    permission_classes = [IsAgentOrAdmin]

    @extend_schema(
        summary="Annuler une coupure programmée",
        request=None,
        responses={200: ScheduledOutageSerializer},
    )
    @transaction.atomic
    def post(self, request, id):
        outage = get_object_or_404(
            ScheduledOutage.objects.select_for_update(),
            pk=id,
        )

        check_outage_permission(request.user, outage)

        # Éviter une deuxième notification d'annulation
        if not outage.is_cancelled:
            outage.is_cancelled = True

            outage.save(update_fields=["is_cancelled"])

            # Prévenir les abonnés
            notify_scheduled_outage(
                "scheduled_cancelled",
                outage,
            )

        return Response(
            serialize_outage(outage, request),
            status=status.HTTP_200_OK,
        )
