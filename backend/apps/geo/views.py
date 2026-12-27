from django.contrib.gis.geos import Point
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotFound
from rest_framework.generics import GenericAPIView, ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.incidents.incident_views import ACTIVE_STATUSES
from apps.incidents.models import Incident

from .models import Neighborhood
from .serializers import (
    IncidentMapQuerySerializer,
    IncidentMapSerializer,
    LocateQuerySerializer,
    NeighborhoodDetailQuerySerializer,
    NeighborhoodFilterSerializer,
    NeighborhoodSerializer,
    NeighborhoodWithAreaSerializer,
)


def validated_query(serializer_class, request):
    query = serializer_class(data=request.query_params.dict())
    query.is_valid(raise_exception=True)
    return query.validated_data


# Route 14 : liste des quartiers
@extend_schema(parameters=[NeighborhoodFilterSerializer])
class NeighborhoodListView(ListAPIView):
    # Le contour est lourd et n'est pas renvoyé ici : on ne le charge pas.
    queryset = Neighborhood.objects.defer("area")
    serializer_class = NeighborhoodSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def filter_queryset(self, queryset):
        city = validated_query(NeighborhoodFilterSerializer, self.request).get("city")
        return queryset.filter(city__iexact=city) if city else queryset


# Route 15 : détail d'un quartier, avec son contour si demandé
class NeighborhoodDetailView(GenericAPIView):
    queryset = Neighborhood.objects.all()
    serializer_class = NeighborhoodSerializer
    permission_classes = [AllowAny]

    @extend_schema(
        parameters=[NeighborhoodDetailQuerySerializer],
        responses=NeighborhoodWithAreaSerializer,
        description="Le champ `area` est présent seulement avec `with_area=true`.",
    )
    def get(self, request, id):
        with_area = validated_query(NeighborhoodDetailQuerySerializer, request)["with_area"]
        queryset = self.get_queryset()
        if with_area:
            serializer_class = NeighborhoodWithAreaSerializer
        else:
            serializer_class = NeighborhoodSerializer
            queryset = queryset.defer("area")
        neighborhood = get_object_or_404(queryset, pk=id)
        return Response(serializer_class(neighborhood, context=self.get_serializer_context()).data)


# Route 16 : quartier qui contient un point GPS
class NeighborhoodLocateView(GenericAPIView):
    queryset = Neighborhood.objects.defer("area")
    serializer_class = NeighborhoodSerializer
    permission_classes = [AllowAny]

    @extend_schema(parameters=[LocateQuerySerializer])
    def get(self, request):
        query = validated_query(LocateQuerySerializer, request)
        point = Point(query["lng"], query["lat"], srid=4326)
        # Même règle que la création d'un signalement (route 20) : limite comprise, premier id si égalité.
        neighborhood = self.get_queryset().filter(area__covers=point).order_by("pk").first()
        if neighborhood is None:
            raise NotFound("Aucun quartier ne correspond à cette position.")
        return Response(self.get_serializer(neighborhood).data)


# Route 19 : carte des incidents actifs, en GeoJSON
@extend_schema(parameters=[IncidentMapQuerySerializer])
class IncidentMapView(ListAPIView):
    queryset = Incident.objects.filter(status__in=ACTIVE_STATUSES)
    serializer_class = IncidentMapSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def filter_queryset(self, queryset):
        query = validated_query(IncidentMapQuerySerializer, self.request)
        if "type" in query:
            queryset = queryset.filter(type=query["type"])
        if "bbox" in query:
            queryset = queryset.filter(center__coveredby=query["bbox"])
        return queryset
