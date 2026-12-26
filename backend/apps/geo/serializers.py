import json
from math import isfinite

from rest_framework import serializers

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
