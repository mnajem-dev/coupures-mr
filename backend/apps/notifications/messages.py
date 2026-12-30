"""Titre et texte des notifications, en français et en arabe."""

from django.utils import timezone

from apps.incidents.incident_views import count_participants
from apps.incidents.models import OutageType

from .models import Notification

Kind = Notification.Kind

SERVICE = {
    "fr": {OutageType.WATER: "d’eau", OutageType.POWER: "d’électricité"},
    "ar": {OutageType.WATER: "المياه", OutageType.POWER: "الكهرباء"},
}

TEXTS = {
    "fr": {
        Kind.INCIDENT_CONFIRMED: (
            "Coupure {service} à {place}",
            "{people} personnes signalent une coupure depuis {start}.",
        ),
        Kind.INCIDENT_RESOLVED: ("Fin de la coupure {service} à {place}", "La coupure a duré de {start} à {end}."),
        Kind.SCHEDULED_PUBLISHED: ("Coupure {service} prévue à {place}", "Du {start} au {end}."),
        Kind.SCHEDULED_CANCELLED: (
            "Coupure {service} annulée à {place}",
            "La coupure prévue du {start} au {end} n’aura pas lieu.",
        ),
    },
    "ar": {
        Kind.INCIDENT_CONFIRMED: ("انقطاع {service} في {place}", "عدد المبلّغين: {people}. بداية الانقطاع: {start}."),
        Kind.INCIDENT_RESOLVED: ("انتهاء انقطاع {service} في {place}", "دام الانقطاع من {start} إلى {end}."),
        Kind.SCHEDULED_PUBLISHED: ("انقطاع مبرمج: {service} في {place}", "من {start} إلى {end}."),
        Kind.SCHEDULED_CANCELLED: (
            "إلغاء انقطاع {service} في {place}",
            "لن يحدث الانقطاع المبرمج من {start} إلى {end}.",
        ),
    },
}

HOUR = {"fr": "%H h %M", "ar": "%H:%M"}
DATE_AND_HOUR = {"fr": "%d/%m à %H h %M", "ar": "%d/%m %H:%M"}


def incident_context(incident):
    return {
        "type": incident.type,
        "start": incident.started_at,
        "end": incident.resolved_at,
        "people": count_participants(incident),
        "formats": HOUR,
    }


def outage_context(outage):
    return {"type": outage.type, "start": outage.start_at, "end": outage.end_at, "formats": DATE_AND_HOUR}


def build_message(kind, language, neighborhood, context):
    """Renvoie (titre, texte) dans la langue de l'utilisateur."""

    def moment(value):
        return timezone.localtime(value).strftime(context["formats"][language]) if value else ""

    values = {
        "service": SERVICE[language][context["type"]],
        "place": neighborhood.name_ar if language == "ar" else neighborhood.name_fr,
        "people": context.get("people"),
        "start": moment(context["start"]),
        "end": moment(context["end"]),
    }
    title, body = TEXTS[language][kind]
    return title.format(**values), body.format(**values)
