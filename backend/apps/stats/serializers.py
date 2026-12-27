from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from apps.geo.serializers import NeighborhoodSerializer
from apps.incidents.models import OutageType

DEFAULT_DAYS = 30


class PeriodSerializer(serializers.Serializer):
    """?from=&to= : jours inclus, à l'heure de Nouakchott. Par défaut, les 30 derniers jours."""

    # « from » est un mot réservé en Python : on ne peut pas l'écrire comme les autres champs
    vars()["from"] = serializers.DateField(required=False, help_text="Premier jour. Par défaut, 30 jours avec `to`.")
    to = serializers.DateField(required=False, help_text="Dernier jour, inclus. Par défaut, aujourd'hui.")

    def validate(self, attrs):
        attrs.setdefault("to", timezone.localdate())
        try:
            attrs.setdefault("from", attrs["to"] - timedelta(days=DEFAULT_DAYS - 1))
        except OverflowError as exc:
            raise serializers.ValidationError({"to": "Date invalide."}) from exc
        if attrs["from"] > attrs["to"]:
            raise serializers.ValidationError({"from": "La date de début doit précéder la date de fin."})
        return attrs


class TypeSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=OutageType.choices, required=False)


class PeriodAndTypeSerializer(PeriodSerializer, TypeSerializer):
    pass


# Réponses
class TypeTotalsSerializer(serializers.Serializer):
    incidents = serializers.IntegerField()
    outage_hours = serializers.FloatField()
    average_duration_minutes = serializers.IntegerField(
        allow_null=True, help_text="Coupures terminées seulement ; null s'il n'y en a pas."
    )


class OverviewSerializer(serializers.Serializer):
    vars()["from"] = serializers.DateField()
    to = serializers.DateField()
    power = TypeTotalsSerializer()
    water = TypeTotalsSerializer()


class NeighborhoodNameSerializer(NeighborhoodSerializer):
    class Meta(NeighborhoodSerializer.Meta):
        fields = ["id", "name"]


class NeighborhoodTotalsSerializer(serializers.Serializer):
    neighborhood = NeighborhoodNameSerializer(source="*")
    incidents = serializers.IntegerField(source="incidents_count")
    outage_hours = serializers.FloatField()


class HourTotalsSerializer(serializers.Serializer):
    hour = serializers.IntegerField(min_value=0, max_value=23)
    incidents = serializers.IntegerField()


class EstimateSerializer(serializers.Serializer):
    incident_id = serializers.IntegerField()
    estimated_end_at = serializers.DateTimeField(allow_null=True)
    confidence = serializers.ChoiceField(choices=["low", "medium", "high"])
