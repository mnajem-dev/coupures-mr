from datetime import timedelta
from math import isfinite

from django.contrib.gis.geos import Point
from django.utils import timezone
from rest_framework import serializers

from apps.geo.models import Neighborhood

from .models import Incident, OutageType, Report


class ReportCreateSerializer(serializers.Serializer):
    client_id = serializers.UUIDField()
    type = serializers.ChoiceField(choices=OutageType.choices)
    lat = serializers.FloatField(required=False, min_value=-90, max_value=90)
    lng = serializers.FloatField(required=False, min_value=-180, max_value=180)
    neighborhood_id = serializers.IntegerField(required=False, min_value=1)
    comment = serializers.CharField(max_length=280, required=False, allow_blank=True)
    photo = serializers.ImageField(required=False)
    reported_at = serializers.DateTimeField()

    def validate_photo(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("La photo ne doit pas dépasser 5 Mo.")
        return value

    def validate_reported_at(self, value):
        if value < timezone.now() - timedelta(hours=12):
            raise serializers.ValidationError("Le signalement date de plus de 12 heures.")
        return value

    def validate(self, attrs):
        has_lat = "lat" in attrs
        has_lng = "lng" in attrs
        has_neighborhood = "neighborhood_id" in attrs

        if has_lat != has_lng:
            raise serializers.ValidationError("La latitude et la longitude sont obligatoires ensemble.")

        if has_lat == has_neighborhood:
            raise serializers.ValidationError("Indiquez soit les coordonnées GPS, soit un quartier.")

        if has_neighborhood:
            try:
                neighborhood = Neighborhood.objects.get(pk=attrs.pop("neighborhood_id"))
            except Neighborhood.DoesNotExist as exc:
                raise serializers.ValidationError({"neighborhood_id": "Quartier introuvable."}) from exc

            location = neighborhood.center

        else:
            lat = attrs.pop("lat")
            lng = attrs.pop("lng")

            if not isfinite(lat) or not isfinite(lng):
                raise serializers.ValidationError("Coordonnées GPS invalides.")

            location = Point(lng, lat, srid=4326)

            neighborhood = Neighborhood.objects.filter(area__covers=location).order_by("pk").first()

            if neighborhood is None:
                raise serializers.ValidationError("Aucun quartier ne correspond à cette position.")

        attrs["location"] = location
        attrs["neighborhood"] = neighborhood

        return attrs


# Réponse de la route 20, pour Swagger
class CreatedReportSerializer(serializers.ModelSerializer):
    incident_id = serializers.IntegerField(allow_null=True)

    class Meta:
        model = Report
        fields = ["id", "client_id", "status", "incident_id"]


class CreatedReportIncidentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Incident
        fields = ["id", "status", "reports_count"]


class ReportCreatedSerializer(serializers.Serializer):
    report = CreatedReportSerializer()
    incident = CreatedReportIncidentSerializer(allow_null=True)


class ReportSerializer(serializers.ModelSerializer):
    lat = serializers.FloatField(source="location.y", read_only=True)
    lng = serializers.FloatField(source="location.x", read_only=True)
    neighborhood = serializers.SerializerMethodField()
    incident_id = serializers.IntegerField(read_only=True, allow_null=True)
    rejection_reason = serializers.CharField(read_only=True, allow_null=True, default=None)

    class Meta:
        model = Report
        fields = [
            "id",
            "client_id",
            "type",
            "lat",
            "lng",
            "neighborhood",
            "incident_id",
            "photo",
            "comment",
            "status",
            "rejection_reason",
            "reported_at",
            "created_at",
        ]

    def get_neighborhood(self, obj) -> dict:
        request = self.context.get("request")
        language = request.headers.get("Accept-Language", "fr") if request else "fr"

        neighborhood = obj.neighborhood
        name = neighborhood.name_ar if language.lower().startswith("ar") else neighborhood.name_fr

        return {
            "id": neighborhood.pk,
            "name": name,
        }
