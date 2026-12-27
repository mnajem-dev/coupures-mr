from django.db import transaction
from rest_framework import serializers

from apps.accounts.models import User
from apps.geo.models import Neighborhood

from .models import Operator, OutageType, ScheduledOutage


class ScheduledOutageWriteSerializer(serializers.ModelSerializer):
    operator = serializers.ChoiceField(
        choices=Operator.choices,
        required=False,
    )

    type = serializers.ChoiceField(
        choices=OutageType.choices,
    )

    title = serializers.CharField(
        max_length=150,
        allow_blank=False,
    )

    description = serializers.CharField(
        required=False,
        allow_blank=True,
    )

    neighborhood_ids = serializers.PrimaryKeyRelatedField(
        queryset=Neighborhood.objects.all(),
        source="neighborhoods",
        many=True,
        allow_empty=False,
    )

    start_at = serializers.DateTimeField()

    end_at = serializers.DateTimeField()

    class Meta:
        model = ScheduledOutage
        fields = [
            "operator",
            "type",
            "title",
            "description",
            "neighborhood_ids",
            "start_at",
            "end_at",
        ]

    def validate_neighborhood_ids(self, value):
        ids = [neighborhood.pk for neighborhood in value]

        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Un quartier ne peut pas être sélectionné plusieurs fois.")

        return value

    def validate(self, attrs):
        user = self.context["request"].user
        instance = self.instance

        # Vérifier les dates
        start_at = attrs.get(
            "start_at",
            instance.start_at if instance else None,
        )

        end_at = attrs.get(
            "end_at",
            instance.end_at if instance else None,
        )

        if start_at and end_at and end_at <= start_at:
            raise serializers.ValidationError({"end_at": "La date de fin doit être supérieure à la date de début."})

        # Déterminer le type de coupure
        outage_type = attrs.get(
            "type",
            instance.type if instance else None,
        )

        # L'opérateur de l'agent vient de son compte
        if user.role == User.Role.AGENT:
            if not user.operator:
                raise serializers.ValidationError({"operator": "Aucun opérateur associé à ce compte."})

            if "operator" in attrs:
                raise serializers.ValidationError({"operator": "Seul un administrateur peut préciser l'opérateur."})

            operator = user.operator
            attrs["operator"] = operator

        # L'administrateur précise l'opérateur
        elif user.role == User.Role.ADMIN:
            operator = attrs.get(
                "operator",
                instance.operator if instance else None,
            )

            if not operator:
                raise serializers.ValidationError({"operator": "L'opérateur est obligatoire."})

        else:
            raise serializers.ValidationError("Vous ne pouvez pas gérer les coupures programmées.")

        # Vérifier la correspondance entre opérateur et type
        expected_operators = {
            OutageType.POWER: Operator.SOMELEC,
            OutageType.WATER: Operator.SNDE,
        }

        if expected_operators.get(outage_type) != operator:
            raise serializers.ValidationError({"type": "Le type de coupure ne correspond pas à l'opérateur."})

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        neighborhoods = validated_data.pop("neighborhoods")

        outage = ScheduledOutage.objects.create(
            created_by=self.context["request"].user,
            **validated_data,
        )

        outage.neighborhoods.set(neighborhoods)

        return outage

    @transaction.atomic
    def update(self, instance, validated_data):
        neighborhoods = validated_data.pop("neighborhoods", None)

        for field, value in validated_data.items():
            setattr(instance, field, value)

        instance.save()

        if neighborhoods is not None:
            instance.neighborhoods.set(neighborhoods)

        return instance


# Affichage des quartiers en français ou en arabe
class ScheduledNeighborhoodSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()

    class Meta:
        model = Neighborhood
        fields = [
            "id",
            "name",
        ]

    def get_name(self, obj) -> str:
        request = self.context.get("request")

        if request:
            language = request.headers.get("Accept-Language", "fr")

            if language.lower().startswith("ar"):
                return obj.name_ar

        return obj.name_fr


# Affichage d'une coupure programmée
class ScheduledOutageSerializer(serializers.ModelSerializer):
    neighborhoods = ScheduledNeighborhoodSerializer(
        many=True,
        read_only=True,
    )

    created_by_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = ScheduledOutage
        fields = [
            "id",
            "operator",
            "type",
            "title",
            "description",
            "neighborhoods",
            "start_at",
            "end_at",
            "created_by_id",
            "is_cancelled",
        ]

        read_only_fields = fields


# Validation des filtres de recherche
class ScheduledOutageFilterSerializer(serializers.Serializer):
    type = serializers.ChoiceField(
        choices=OutageType.choices,
        required=False,
    )

    neighborhood = serializers.IntegerField(
        min_value=1,
        required=False,
    )

    def get_fields(self):
        fields = super().get_fields()

        fields["from"] = serializers.DateField(required=False)
        fields["to"] = serializers.DateField(required=False)

        return fields

    def validate(self, attrs):
        start_date = attrs.get("from")
        end_date = attrs.get("to")

        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError(
                {"to": "La date de fin doit être supérieure ou égale à la date de début."}
            )

        return attrs
