from rest_framework import serializers

from .models import User
from .serializers import UserSerializer


class AdminUserSerializer(UserSerializer):
    """Routes 12 et 13 seulement : les autres routes ne renvoient jamais `blocked_reason`."""

    class Meta(UserSerializer.Meta):
        fields = [*UserSerializer.Meta.fields, "blocked_reason"]
        read_only_fields = fields


class AdminUserFilterSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=User.Role.choices, required=False)
    search = serializers.CharField(required=False, allow_blank=True, help_text="Nom ou numéro de téléphone.")


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["role", "operator", "is_blocked"]

    def validate(self, attrs):
        role = attrs.get("role", self.instance.role)
        if role == User.Role.AGENT:
            # Sans opérateur, un agent ne pourrait agir sur aucun incident.
            if {"role", "operator"} & attrs.keys() and not attrs.get("operator", self.instance.operator):
                raise serializers.ValidationError({"operator": "Un agent doit avoir un opérateur."})
        elif attrs.get("operator"):
            raise serializers.ValidationError({"operator": "Seul un agent a un opérateur."})
        elif "role" in attrs:
            attrs["operator"] = None
        if attrs.get("is_blocked") is False:
            attrs["blocked_reason"] = None
        return attrs
