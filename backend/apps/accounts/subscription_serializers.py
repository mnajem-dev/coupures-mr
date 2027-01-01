from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from apps.geo.models import Neighborhood
from apps.stats.serializers import NeighborhoodNameSerializer

from .models import Device, Subscription


class DeviceSerializer(serializers.ModelSerializer):
    # Déclaré ici : un jeton déjà connu répond 200, pas 400. Expo refuse tout un lot de messages
    # si un seul jeton est mal formé, donc on vérifie la forme à l'enregistrement.
    expo_token = serializers.RegexField(
        r"^Expo(nent)?PushToken\[[^\[\]\s]+\]\Z",
        max_length=255,
        error_messages={"invalid": _("Enter a valid value.")},
    )

    class Meta:
        model = Device
        fields = ["id", "expo_token", "platform"]


class SubscriptionSerializer(serializers.ModelSerializer):
    neighborhood = NeighborhoodNameSerializer(read_only=True)

    class Meta:
        model = Subscription
        fields = ["id", "neighborhood", "types", "notify_end"]


class SubscriptionCreateSerializer(serializers.ModelSerializer):
    neighborhood_id = serializers.PrimaryKeyRelatedField(
        source="neighborhood", queryset=Neighborhood.objects.defer("area")
    )

    class Meta:
        model = Subscription
        fields = ["neighborhood_id", "types", "notify_end"]


class SubscriptionUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subscription
        fields = ["types", "notify_end"]
