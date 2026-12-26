from django.contrib.auth.password_validation import validate_password
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from .models import User
from .phones import normalize_phone


class PhoneField(serializers.CharField):
    # Message de Django, déjà traduit en français et en arabe.
    default_error_messages = {"invalid_phone": _("Enter a valid value.")}

    def to_internal_value(self, data):
        phone = normalize_phone(super().to_internal_value(data))
        if phone is None:
            self.fail("invalid_phone")
        return phone


class UserSerializer(serializers.ModelSerializer):
    # Un nombre dans le contrat ; DRF renverrait le décimal en texte.
    reliability = serializers.FloatField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "phone",
            "full_name",
            "role",
            "operator",
            "language",
            "reliability",
            "is_blocked",
            "created_at",
        ]
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    # Déclaré ici : un numéro déjà pris répond 409 (`duplicate`), pas 400.
    phone = PhoneField()
    password = serializers.CharField(
        max_length=128, write_only=True, trim_whitespace=False, validators=[validate_password]
    )

    class Meta:
        model = User
        fields = ["phone", "password", "full_name", "language"]


class LoginSerializer(serializers.Serializer):
    phone = PhoneField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class ProfileSerializer(serializers.ModelSerializer):
    """Les seuls champs qu'un utilisateur peut changer lui-même."""

    class Meta:
        model = User
        fields = ["full_name", "language"]


# Réponses, pour Swagger
class SessionSerializer(serializers.Serializer):
    user = UserSerializer()
    access = serializers.CharField()
    refresh = serializers.CharField()


class AccessSerializer(serializers.Serializer):
    access = serializers.CharField()
