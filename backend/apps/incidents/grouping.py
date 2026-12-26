"""Regroupement des signalements en incidents — responsable : Oussama.

Règles du contrat (« Cycle de vie d'un incident ») : un signalement rejoint un incident actif du même type,
à moins de 500 m et commencé à moins de 2 h d'écart. Sinon il crée un incident.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.gis.db.models import Collect
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.measure import D
from django.db import connection, transaction
from django.db.models import Count, Min

from apps.realtime.broadcast import broadcast

from .incident_serializers import incidents_with_confirmations
from .incident_views import ACTIVE_STATUSES, update_incident_after_confirmation
from .models import Confirmation, Incident, OutageType, Report, ScheduledOutage

# Premier nombre du verrou PostgreSQL : le numéro de l'issue, pour ne pas gêner d'autres verrous
LOCK_NAMESPACE = 23


@transaction.atomic
def attach_report(report):
    """Rattache le signalement à un incident proche, ou crée l'incident. Renvoie l'incident à jour."""
    lock_grouping(report.type)

    incident = find_incident(report)
    created = incident is None
    if created:
        incident = create_incident(report)

    report.incident = incident
    report.status = Report.Status.ATTACHED
    report.save(update_fields=["incident", "status"])

    refresh_from_reports(incident)
    # Un signalement compte comme un « Moi aussi » : gravité, puis passage à « confirmé » au seuil
    update_incident_after_confirmation(incident, Confirmation.Kind.STILL_OUT)

    broadcast_incident("incident.created" if created else "incident.updated", incident)
    return incident


def lock_grouping(outage_type):
    """Un seul regroupement à la fois par type : deux signalements simultanés ne créent pas deux incidents."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [LOCK_NAMESPACE, OutageType.values.index(outage_type)])


def find_incident(report):
    """L'incident actif le plus proche qui respecte les règles, ou None."""
    window = timedelta(hours=settings.GROUPING_WINDOW_HOURS)
    return (
        Incident.objects.select_for_update()
        .filter(
            type=report.type,
            status__in=ACTIVE_STATUSES,
            # Dans les deux sens : un signalement envoyé au retour du réseau peut être antérieur à l'incident
            started_at__gt=report.reported_at - window,
            started_at__lt=report.reported_at + window,
        )
        .annotate(distance=Distance("center", report.location))
        .filter(distance__lt=D(m=settings.GROUPING_RADIUS_METERS))
        .order_by("distance", "id")
        .first()
    )


def create_incident(report):
    scheduled_outage = ScheduledOutage.objects.filter(
        type=report.type,
        is_cancelled=False,
        neighborhoods=report.neighborhood,
        start_at__lte=report.reported_at,
        end_at__gte=report.reported_at,
    ).first()

    return Incident.objects.create(
        type=report.type,
        neighborhood=report.neighborhood,
        center=report.location,
        scheduled_outage=scheduled_outage,
        started_at=report.reported_at,
    )


def refresh_from_reports(incident):
    """Recalcule le nombre de signalements, le centre et l'heure de début."""
    totals = (
        incident.reports.exclude(status=Report.Status.REJECTED)
        .order_by()
        .aggregate(count=Count("id"), points=Collect("location"), first=Min("reported_at"))
    )
    incident.reports_count = totals["count"]
    incident.center = totals["points"].centroid
    incident.started_at = min(incident.started_at, totals["first"])
    incident.save(update_fields=["reports_count", "center", "started_at"])


def broadcast_incident(event, incident):
    """Prévient les cartes ouvertes, une fois la transaction validée."""
    current = incidents_with_confirmations(None).get(pk=incident.pk)
    data = {
        "id": current.pk,
        "status": current.status,
        "reports_count": current.reports_count,
        "still_out_count": current.still_out_count,
        "restored_count": current.restored_count,
        "severity": current.severity,
        "center": {"lat": current.center.y, "lng": current.center.x},
    }
    transaction.on_commit(lambda: broadcast(event, data), robust=True)
