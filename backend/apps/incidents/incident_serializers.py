from django.db.models import CharField, Count, OuterRef, Q, Subquery, Value
from rest_framework import serializers

from .models import Confirmation, Incident, IncidentEvent


# Récupérer les incidents avec les compteurs de confirmations
def incidents_with_confirmations(user):
    queryset = Incident.objects.select_related("neighborhood").annotate(
        still_out_count=Count(
            "confirmations",
            filter=Q(confirmations__kind=Confirmation.Kind.STILL_OUT),
        ),
        restored_count=Count(
            "confirmations",
            filter=Q(confirmations__kind=Confirmation.Kind.RESTORED),
        ),
    )

    if user and user.is_authenticated:
        personal_confirmation = (
            Confirmation.objects.filter(
                incident_id=OuterRef("pk"),
                user=user,
            )
            .order_by("-created_at", "-pk")
            .values("kind")[:1]
        )

        queryset = queryset.annotate(my_confirmation=Subquery(personal_confirmation))

    else:
        queryset = queryset.annotate(
            my_confirmation=Value(
                None,
                output_field=CharField(),
            )
        )

    return queryset.order_by("-started_at", "-id")


# Routes 23 et 24 : liste et détail des incidents
class IncidentSerializer(serializers.ModelSerializer):
    neighborhood = serializers.SerializerMethodField()
    center = serializers.SerializerMethodField()

    still_out_count = serializers.IntegerField(read_only=True)

    restored_count = serializers.IntegerField(read_only=True)

    my_confirmation = serializers.CharField(
        read_only=True,
        allow_null=True,
    )

    assigned_agent_id = serializers.IntegerField(
        read_only=True,
        allow_null=True,
    )

    scheduled_outage_id = serializers.IntegerField(
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Incident

        fields = [
            "id",
            "type",
            "status",
            "severity",
            "neighborhood",
            "center",
            "reports_count",
            "still_out_count",
            "restored_count",
            "assigned_agent_id",
            "scheduled_outage_id",
            "started_at",
            "estimated_end_at",
            "resolved_at",
            "my_confirmation",
        ]

    def get_neighborhood(self, obj) -> dict:
        request = self.context.get("request")

        language = request.headers.get("Accept-Language", "fr") if request else "fr"

        neighborhood = obj.neighborhood

        name = neighborhood.name_ar if language.lower().startswith("ar") else neighborhood.name_fr

        return {
            "id": neighborhood.id,
            "name": name,
        }

    def get_center(self, obj) -> dict:
        return {
            "lat": obj.center.y,
            "lng": obj.center.x,
        }


# Route 25 : historique des incidents
class IncidentEventSerializer(serializers.ModelSerializer):
    incident_id = serializers.IntegerField(read_only=True)

    actor_id = serializers.IntegerField(
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = IncidentEvent

        fields = [
            "id",
            "incident_id",
            "actor_id",
            "from_status",
            "to_status",
            "note",
            "created_at",
        ]


# Route 26 : confirmation d'une coupure
class ConfirmationSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=Confirmation.Kind.choices)
