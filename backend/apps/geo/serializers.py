import json
from math import isfinite

from django.contrib.gis.geos import Polygon
from rest_framework import serializers
from rest_framework_gis.serializers import GeoFeatureModelSerializer

from apps.incidents.models import Incident, OutageType

from .models import Neighborhood


class NeighborhoodSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    center = serializers.SerializerMethodField()

    class Meta:
        model = Neighborhood
        fields = ["id", "name", "moughataa", "city", "center"]

    def get_name(self, obj) -> str:
        request = self.context.get("request")
        language = request.headers.get("Accept-Language", "fr") if request else "fr"
        return obj.name_ar if language.lower().startswith("ar") else obj.name_fr

    def get_center(self, obj) -> dict[str, float]:
        return {"lat": obj.center.y, "lng": obj.center.x}


class NeighborhoodWithAreaSerializer(NeighborhoodSerializer):
    area = serializers.SerializerMethodField(help_text="MultiPolygon GeoJSON (lng, lat), avec `with_area=true`.")

    class Meta(NeighborhoodSerializer.Meta):
        fields = [*NeighborhoodSerializer.Meta.fields, "area"]

    def get_area(self, obj) -> dict:
        return json.loads(obj.area.geojson)


class NeighborhoodFilterSerializer(serializers.Serializer):
    city = serializers.CharField(required=False)


class NeighborhoodDetailQuerySerializer(serializers.Serializer):
    with_area = serializers.BooleanField(default=False)


class LocateQuerySerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)

    def _finite(self, value):
        # « nan » passe les bornes min et max : il faut le refuser à part.
        if not isfinite(value):
            raise serializers.ValidationError("Coordonnée GPS invalide.")
        return value

    validate_lat = _finite
    validate_lng = _finite


class IncidentMapSerializer(GeoFeatureModelSerializer):
    """Un incident en Feature GeoJSON ; une liste donne une FeatureCollection."""

    class Meta:
        model = Incident
        geo_field = "center"
        # Le contrat place l'id dans `properties`, pas à la racine de la Feature.
        id_field = False
        fields = ["id", "type", "status", "severity", "reports_count", "started_at"]


class IncidentMapQuerySerializer(serializers.Serializer):
    bbox = serializers.CharField(required=False, help_text="Zone visible : `lng1,lat1,lng2,lat2`.")
    type = serializers.ChoiceField(choices=OutageType.choices, required=False)

    def validate_bbox(self, value):
        """Transforme « lng1,lat1,lng2,lat2 » en rectangle, quel que soit l'ordre des deux coins."""
        try:
            lng1, lat1, lng2, lat2 = (float(part) for part in value.split(","))
        except ValueError as error:
            raise serializers.ValidationError("Format attendu : lng1,lat1,lng2,lat2.") from error
        # Ces comparaisons sont fausses pour « nan » et « inf », qui sont donc refusés aussi.
        if not all(-180 <= lng <= 180 for lng in (lng1, lng2)) or not all(-90 <= lat <= 90 for lat in (lat1, lat2)):
            raise serializers.ValidationError("Longitude entre -180 et 180, latitude entre -90 et 90.")
        box = Polygon.from_bbox((min(lng1, lng2), min(lat1, lat2), max(lng1, lng2), max(lat1, lat2)))
        box.srid = 4326
        return box
