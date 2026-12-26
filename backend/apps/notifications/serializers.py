from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    incident_id = serializers.IntegerField(read_only=True, allow_null=True)
    scheduled_outage_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = Notification
        fields = ["id", "kind", "incident_id", "scheduled_outage_id", "title", "body", "sent_at", "read_at"]


class NotificationFilterSerializer(serializers.Serializer):
    unread = serializers.BooleanField(required=False, help_text="`true` : seulement les non lues")
