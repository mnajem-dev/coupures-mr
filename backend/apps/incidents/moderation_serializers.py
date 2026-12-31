from rest_framework import serializers

from apps.accounts.models import User

from .models import Report
from .serializers import ReportSerializer


# Informations de l'auteur accessibles à la modération
# Contrat API v1.1.1 : aucun numéro de téléphone
class ModerationAuthorSerializer(serializers.ModelSerializer):
    reliability = serializers.FloatField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "full_name",
            "reliability",
            "is_blocked",
        ]

        read_only_fields = fields


# Routes 33 et 34 - Signalement avec son auteur
class ModerationReportSerializer(ReportSerializer):
    author = ModerationAuthorSerializer(
        source="user",
        read_only=True,
    )

    class Meta(ReportSerializer.Meta):
        fields = [
            *ReportSerializer.Meta.fields,
            "author",
        ]

        read_only_fields = fields


# Route 33 - Validation des filtres
class ModerationReportFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=Report.Status.choices,
        required=False,
    )

    suspect = serializers.BooleanField(
        required=False,
    )


# Routes 34 et 35 - Validation du motif
class ModerationReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(
        max_length=280,
        required=True,
        allow_blank=False,
        trim_whitespace=True,
        error_messages={
            "required": "Le motif est obligatoire.",
            "blank": "Le motif ne doit pas être vide.",
            "max_length": "Le motif ne doit pas dépasser 280 caractères.",
            "null": "Le motif ne peut pas être nul.",
        },
    )


# Route 35 - Réponse après le blocage d'un utilisateur
class ModerationBlockedUserSerializer(ModerationAuthorSerializer):
    class Meta(ModerationAuthorSerializer.Meta):
        fields = [
            *ModerationAuthorSerializer.Meta.fields,
            "blocked_reason",
        ]

        read_only_fields = fields
