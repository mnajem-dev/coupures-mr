import csv

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.negotiation import BaseContentNegotiation
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAgentModeratorOrAdmin
from apps.geo.serializers import NeighborhoodSerializer
from apps.geo.views import validated_query
from apps.incidents.models import Incident

from . import queries
from .estimation import estimate
from .serializers import (
    EstimateSerializer,
    HourTotalsSerializer,
    NeighborhoodTotalsSerializer,
    OverviewSerializer,
    PeriodAndTypeSerializer,
    PeriodSerializer,
    TypeSerializer,
)


# Route 39 : chiffres par type
class OverviewView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(parameters=[PeriodSerializer], responses=OverviewSerializer)
    def get(self, request):
        period = validated_query(PeriodSerializer, request)
        return Response(OverviewSerializer(queries.overview(period)).data)


# Route 40 : classement des quartiers
class NeighborhoodRankingView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(parameters=[PeriodAndTypeSerializer], responses=NeighborhoodTotalsSerializer(many=True))
    def get(self, request):
        query = validated_query(PeriodAndTypeSerializer, request)
        ranking = queries.neighborhood_ranking(query, query.get("type"))
        return Response(NeighborhoodTotalsSerializer(ranking, many=True, context={"request": request}).data)


# Route 41 : coupures par heure de la journée
class HoursView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(parameters=[TypeSerializer], responses=HourTotalsSerializer(many=True))
    def get(self, request):
        outage_type = validated_query(TypeSerializer, request).get("type")
        return Response(queries.incidents_by_hour(outage_type))


class IgnoreAccept(BaseContentNegotiation):
    """La route répond toujours en CSV : un client qui demande `Accept: text/csv` ne doit pas recevoir 406."""

    def select_parser(self, request, parsers):
        return parsers[0]

    def select_renderer(self, request, renderers, format_suffix=None):
        return renderers[0], renderers[0].media_type


CSV_COLUMNS = [
    "id",
    "type",
    "status",
    "severity",
    "neighborhood",
    "reports_count",
    "started_at",
    "resolved_at",
    "duration_minutes",
]


# Route 42 : fichier CSV des incidents
class ExportView(APIView):
    permission_classes = [IsAgentModeratorOrAdmin]
    content_negotiation_class = IgnoreAccept

    @extend_schema(
        summary="Exporter les incidents en CSV",
        description=(
            "**Qui :** Agent, Modérateur, Admin\n\n"
            "Tous les incidents de la période, avec leur statut. Séparateur `;` et UTF-8 avec BOM, pour Excel."
        ),
        parameters=[PeriodSerializer],
        responses={(200, "text/csv"): OpenApiResponse(OpenApiTypes.STR, description="Fichier CSV")},
    )
    def get(self, request):
        period = validated_query(PeriodSerializer, request)
        names = NeighborhoodSerializer(context={"request": request})

        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="incidents_{period["from"]}_{period["to"]}.csv"'
        response.write("\ufeff")  # BOM : sans lui, Excel affiche mal les accents et l'arabe
        writer = csv.writer(response, delimiter=";")
        writer.writerow(CSV_COLUMNS)

        incidents = queries.incidents_between(period).select_related("neighborhood").defer("neighborhood__area")
        for incident in incidents.order_by("started_at", "id"):
            end = incident.resolved_at
            writer.writerow(
                [
                    incident.pk,
                    incident.type,
                    incident.status,
                    incident.severity,
                    names.get_name(incident.neighborhood),
                    incident.reports_count,
                    local(incident.started_at),
                    local(end) if end else "",
                    round((end - incident.started_at).total_seconds() / 60) if end else "",
                ]
            )
        return response


# Route 43 : fin estimée d'une coupure
class EstimateView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=EstimateSerializer)
    def get(self, request, id):
        incident = get_object_or_404(Incident.objects.select_related("scheduled_outage"), pk=id)
        end, confidence = estimate(incident)
        data = {"incident_id": incident.pk, "estimated_end_at": end, "confidence": confidence}
        return Response(EstimateSerializer(data).data)


def local(moment):
    return timezone.localtime(moment).strftime("%Y-%m-%d %H:%M")
