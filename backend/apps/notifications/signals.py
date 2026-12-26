"""Chaque changement de statut écrit un IncidentEvent : c'est lui qui déclenche la notification."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.incidents.models import Incident, IncidentEvent

from .models import Notification
from .tasks import notify

KIND_BY_STATUS = {
    Incident.Status.CONFIRMED: Notification.Kind.INCIDENT_CONFIRMED,
    Incident.Status.RESOLVED: Notification.Kind.INCIDENT_RESOLVED,
}


@receiver(post_save, sender=IncidentEvent)
def notify_status_change(instance, created, **kwargs):
    if created and instance.to_status in KIND_BY_STATUS:
        notify(KIND_BY_STATUS[instance.to_status].value, incident=instance.incident)
