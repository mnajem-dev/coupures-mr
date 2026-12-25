"""Historique des notifications — responsable : Oussama (envoi par Celery)."""

from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Kind(models.TextChoices):
        INCIDENT_CONFIRMED = "incident_confirmed", "Incident confirmé"
        INCIDENT_RESOLVED = "incident_resolved", "Incident résolu"
        SCHEDULED_PUBLISHED = "scheduled_published", "Coupure programmée publiée"
        SCHEDULED_CANCELLED = "scheduled_cancelled", "Coupure programmée annulée"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=19, choices=Kind.choices, default=Kind.INCIDENT_CONFIRMED)
    incident = models.ForeignKey(
        "incidents.Incident", on_delete=models.SET_NULL, null=True, blank=True, related_name="notifications"
    )
    # Rempli pour scheduled_published et scheduled_cancelled
    scheduled_outage = models.ForeignKey(
        "incidents.ScheduledOutage", on_delete=models.SET_NULL, null=True, blank=True, related_name="notifications"
    )
    title = models.CharField(max_length=150)
    body = models.CharField(max_length=500)
    sent_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-sent_at"]
