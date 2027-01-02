"""Estimation de la fin d'une coupure, d'après la durée des coupures passées.

On compare avec les coupures résolues du même type qui ont duré plus longtemps que la coupure actuelle : si elle
dure depuis 3 h, celles qui ont fini en 1 h n'apprennent plus rien. La durée estimée est leur médiane, moins sensible
aux cas extrêmes que la moyenne.
"""

from statistics import median, quantiles

from django.db.models import F
from django.utils import timezone

from apps.incidents.models import Incident

# En dessous, le quartier n'a pas assez d'historique : on prend toute la ville
MIN_IN_NEIGHBORHOOD = 8

# Confiance : (niveau, nombre minimum de coupures comparables, dispersion maximum)
CONFIDENCE = [("high", 20, 0.5), ("medium", 8, 1.0)]


def estimate(incident):
    """Renvoie (fin estimée ou None, confiance)."""
    if incident.status == Incident.Status.RESOLVED:
        return incident.resolved_at, "high"
    if incident.status == Incident.Status.REJECTED:
        return None, "low"

    now = timezone.now()
    planned = incident.scheduled_outage
    if planned and not planned.is_cancelled and planned.end_at > now:
        return planned.end_at, "high"

    durations = longer_durations(incident, now - incident.started_at)
    if not durations:
        return None, "low"
    return incident.started_at + median(durations), confidence(durations)


def longer_durations(incident, elapsed):
    """Durées des coupures passées comparables, du quartier si possible, sinon de toute la ville."""
    rows = (
        Incident.objects.filter(
            type=incident.type,
            status=Incident.Status.RESOLVED,
            resolved_at__gt=F("started_at") + elapsed,
        )
        .order_by()
        .values_list("neighborhood_id", "started_at", "resolved_at")
    )
    past = [(neighborhood, end - start) for neighborhood, start, end in rows]
    nearby = [duration for neighborhood, duration in past if neighborhood == incident.neighborhood_id]
    return nearby if len(nearby) >= MIN_IN_NEIGHBORHOOD else [duration for _, duration in past]


def confidence(durations):
    """Plus il y a de coupures comparables, et plus leurs durées se ressemblent, plus la confiance est forte."""
    if len(durations) < 2:
        return "low"
    seconds = [duration.total_seconds() for duration in durations]
    first, middle, third = quantiles(seconds, n=4, method="inclusive")
    spread = (third - first) / middle  # écart de la moitié centrale, par rapport à la médiane
    for level, minimum, maximum in CONFIDENCE:
        if len(seconds) >= minimum and spread <= maximum:
            return level
    return "low"
