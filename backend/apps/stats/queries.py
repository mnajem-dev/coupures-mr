"""Calculs des statistiques, faits par PostgreSQL."""

from datetime import timedelta

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q, Sum
from django.db.models.functions import Coalesce, ExtractHour, Now

from apps.geo.models import Neighborhood
from apps.incidents.models import Incident, OutageType

# Une coupure compte dès qu'elle est confirmée. Un signalement isolé (`reported`) peut être une erreur et n'a pas
# de fin : ses heures augmenteraient sans arrêt. Un incident `rejected` est un faux signalement.
COUNTED = [Incident.Status.CONFIRMED, Incident.Status.IN_PROGRESS, Incident.Status.RESOLVED]

# Une coupure en cours compte jusqu'à maintenant
DURATION = ExpressionWrapper(Coalesce("resolved_at", Now()) - F("started_at"), output_field=DurationField())


def incidents_between(period):
    """Incidents commencés dans la période, jours de début et de fin inclus."""
    return Incident.objects.filter(started_at__date__gte=period["from"], started_at__date__lte=period["to"])


def hours(duration):
    return round((duration or timedelta()) / timedelta(hours=1), 1)


def overview(period):
    rows = (
        incidents_between(period)
        .filter(status__in=COUNTED)
        .order_by()
        .values("type")
        .annotate(
            count=Count("id"),
            total=Sum(DURATION),
            average=Avg(DURATION, filter=Q(status=Incident.Status.RESOLVED)),
        )
    )
    by_type = {row["type"]: row for row in rows}

    result = dict(period)
    for outage_type in OutageType.values:
        row = by_type.get(outage_type, {"count": 0, "total": None, "average": None})
        result[outage_type] = {
            "incidents": row["count"],
            "outage_hours": hours(row["total"]),
            "average_duration_minutes": row["average"] and round(row["average"] / timedelta(minutes=1)),
        }
    return result


def neighborhood_ranking(period, outage_type=None):
    """Quartiers touchés, du plus grand nombre d'heures de coupure au plus petit."""
    incidents = incidents_between(period).filter(status__in=COUNTED)
    if outage_type:
        incidents = incidents.filter(type=outage_type)
    totals = {
        row["neighborhood"]: row
        for row in incidents.order_by().values("neighborhood").annotate(count=Count("id"), total=Sum(DURATION))
    }

    neighborhoods = list(Neighborhood.objects.defer("area").filter(pk__in=totals))
    for neighborhood in neighborhoods:
        row = totals[neighborhood.pk]
        neighborhood.incidents_count = row["count"]
        neighborhood.outage_hours = hours(row["total"])
    return sorted(neighborhoods, key=lambda item: (-totals[item.pk]["total"], item.pk))


def incidents_by_hour(outage_type=None):
    """Toujours 24 lignes, selon l'heure de début à Nouakchott."""
    incidents = Incident.objects.filter(status__in=COUNTED)
    if outage_type:
        incidents = incidents.filter(type=outage_type)
    counts = dict(
        incidents.order_by()
        .annotate(hour=ExtractHour("started_at"))
        .values("hour")
        .annotate(count=Count("id"))
        .values_list("hour", "count")
    )
    return [{"hour": hour, "incidents": counts.get(hour, 0)} for hour in range(24)]
