"""Signalements, incidents, confirmations, historique et coupures programmées — responsable : Khyarhom.

Le regroupement des signalements en incidents est écrit par Oussama (apps/incidents/grouping.py).
"""

from django.conf import settings
from django.contrib.gis.db import models


class OutageType(models.TextChoices):
    WATER = "water", "Eau"
    POWER = "power", "Électricité"


class Operator(models.TextChoices):
    SOMELEC = "somelec", "SOMELEC"
    SNDE = "snde", "SNDE"


class ScheduledOutage(models.Model):
    operator = models.CharField(max_length=10, choices=Operator.choices)
    type = models.CharField(max_length=5, choices=OutageType.choices)
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    neighborhoods = models.ManyToManyField("geo.Neighborhood", related_name="scheduled_outages")
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    is_cancelled = models.BooleanField(default=False)

    class Meta:
        ordering = ["start_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(end_at__gt=models.F("start_at")), name="outage_end_after_start"),
        ]


class Incident(models.Model):
    class Status(models.TextChoices):
        REPORTED = "reported", "Signalé"
        CONFIRMED = "confirmed", "Confirmé"
        IN_PROGRESS = "in_progress", "Pris en charge"
        RESOLVED = "resolved", "Résolu"
        REJECTED = "rejected", "Rejeté"

    class Severity(models.TextChoices):
        LOW = "low", "Faible"
        MEDIUM = "medium", "Moyenne"
        HIGH = "high", "Forte"

    # Transitions autorisées (voir « Cycle de vie d'un incident » dans le contrat)
    TRANSITIONS = {
        Status.REPORTED: {Status.CONFIRMED, Status.REJECTED},
        Status.CONFIRMED: {Status.IN_PROGRESS, Status.RESOLVED, Status.REJECTED},
        Status.IN_PROGRESS: {Status.RESOLVED, Status.REJECTED},
        Status.RESOLVED: set(),
        Status.REJECTED: set(),
    }

    type = models.CharField(max_length=5, choices=OutageType.choices)
    neighborhood = models.ForeignKey("geo.Neighborhood", on_delete=models.PROTECT, related_name="incidents")
    center = models.PointField(srid=4326)
    status = models.CharField(max_length=11, choices=Status.choices, default=Status.REPORTED)
    severity = models.CharField(max_length=6, choices=Severity.choices, default=Severity.LOW)
    reports_count = models.PositiveIntegerField(default=0)
    assigned_agent = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_incidents"
    )
    scheduled_outage = models.ForeignKey(
        ScheduledOutage, on_delete=models.SET_NULL, null=True, blank=True, related_name="incidents"
    )
    started_at = models.DateTimeField()
    estimated_end_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["status", "type"])]

    def can_transition_to(self, new_status):
        return new_status in self.TRANSITIONS[self.status]


class Report(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        ATTACHED = "attached", "Rattaché"
        REJECTED = "rejected", "Rejeté"

    client_id = models.UUIDField(unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports")
    type = models.CharField(max_length=5, choices=OutageType.choices)
    location = models.PointField(srid=4326)
    neighborhood = models.ForeignKey("geo.Neighborhood", on_delete=models.PROTECT, related_name="reports")
    incident = models.ForeignKey(Incident, on_delete=models.SET_NULL, null=True, blank=True, related_name="reports")
    photo = models.ImageField(upload_to="reports/%Y/%m/", null=True, blank=True)
    comment = models.CharField(max_length=280, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    rejection_reason = models.CharField(max_length=280, null=True, blank=True)
    reported_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Confirmation(models.Model):
    class Kind(models.TextChoices):
        STILL_OUT = "still_out", "Moi aussi"
        RESTORED = "restored", "C'est revenu"

    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="confirmations")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="confirmations")
    kind = models.CharField(max_length=9, choices=Kind.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["incident", "user", "kind"], name="unique_confirmation")]


class IncidentEvent(models.Model):
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    from_status = models.CharField(max_length=11, choices=Incident.Status.choices, blank=True)
    to_status = models.CharField(max_length=11, choices=Incident.Status.choices)
    note = models.CharField(max_length=280, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
