"""Envoi des notifications par Celery et Expo Push — responsable : Oussama.

notify() met la tâche en file ; le worker enregistre les notifications, puis les envoie aux téléphones.
"""

import requests
from celery import shared_task
from django.db import transaction

from apps.accounts.models import Device, Subscription
from apps.incidents.models import Incident, ScheduledOutage

from .messages import build_message, incident_context, outage_context
from .models import Notification

EXPO_URL = "https://exp.host/--/api/v2/push/"
EXPO_BATCH = 100  # maximum accepté par Expo en une requête
RECEIPT_DELAY = 15 * 60  # délai conseillé par Expo avant de lire les reçus

# Expo ou le réseau en panne : on réessaie 5 fois, de plus en plus tard
RETRY = {"autoretry_for": (requests.RequestException,), "retry_backoff": 10, "max_retries": 5}


def notify(kind, *, incident=None, scheduled_outage=None):
    """Prévient les abonnés du quartier, une fois la transaction validée.

    Coupures programmées : notify("scheduled_published", scheduled_outage=outage), après outage.neighborhoods.set(...).
    """

    def enqueue():
        # Sans abonné, inutile de réveiller le worker
        if find_subscriptions(kind, incident or scheduled_outage).exists():
            notify_subscribers.delay(kind, incident and incident.pk, scheduled_outage and scheduled_outage.pk)

    # robust : Redis en panne ne doit pas faire échouer la requête du citoyen
    transaction.on_commit(enqueue, robust=True)


def find_subscriptions(kind, source):
    neighborhoods = [source.neighborhood_id] if isinstance(source, Incident) else source.neighborhoods.all()
    subscriptions = Subscription.objects.filter(
        neighborhood__in=neighborhoods,
        types__in=[source.type, Subscription.Types.BOTH],
        user__is_active=True,
        user__is_blocked=False,
    )
    if kind == Notification.Kind.INCIDENT_RESOLVED:
        subscriptions = subscriptions.filter(notify_end=True)
    return subscriptions


@shared_task
def notify_subscribers(kind, incident_id=None, scheduled_outage_id=None):
    if incident_id:
        source = Incident.objects.get(pk=incident_id)
        context, link = incident_context(source), {"incident": source}
    else:
        source = ScheduledOutage.objects.get(pk=scheduled_outage_id)
        context, link = outage_context(source), {"scheduled_outage": source}

    already_notified = Notification.objects.filter(kind=kind, **link).values("user_id")
    subscriptions = (
        find_subscriptions(kind, source)
        .exclude(user_id__in=already_notified)
        .select_related("user", "neighborhood")
        # Abonné à plusieurs quartiers de la même coupure programmée : une seule notification
        .order_by("user_id", "id")
        .distinct("user_id")
    )

    notifications = []
    for subscription in subscriptions:
        title, body = build_message(kind, subscription.user.language, subscription.neighborhood, context)
        notifications.append(Notification(user=subscription.user, kind=kind, title=title, body=body, **link))
    Notification.objects.bulk_create(notifications)

    by_user = {notification.user_id: notification for notification in notifications}
    messages = [
        {
            "to": device.expo_token,
            "title": by_user[device.user_id].title,
            "body": by_user[device.user_id].body,
            "sound": "default",
            # Lu par l'app mobile pour ouvrir le bon écran
            "data": {
                "notification_id": by_user[device.user_id].pk,
                "kind": kind,
                "incident_id": incident_id,
                "scheduled_outage_id": scheduled_outage_id,
            },
        }
        for device in Device.objects.filter(user_id__in=by_user).order_by("id")
    ]
    for start in range(0, len(messages), EXPO_BATCH):
        send_push.delay(messages[start : start + EXPO_BATCH])


@shared_task(**RETRY)
def send_push(messages):
    tickets = post_to_expo("send", messages)
    pushed = list(zip(messages, tickets, strict=False))
    forget_devices([message["to"] for message, ticket in pushed if is_unregistered(ticket)])

    tokens = {ticket["id"]: message["to"] for message, ticket in pushed if ticket.get("status") == "ok"}
    if tokens:
        check_receipts.apply_async([tokens], countdown=RECEIPT_DELAY)


@shared_task(**RETRY)
def check_receipts(tokens):
    """Les reçus disent si Google ou Apple a refusé le téléphone (app désinstallée, par exemple)."""
    receipts = post_to_expo("getReceipts", {"ids": list(tokens)})
    forget_devices([tokens[ticket] for ticket, receipt in receipts.items() if is_unregistered(receipt)])


def post_to_expo(path, payload):
    response = requests.post(EXPO_URL + path, json=payload, timeout=15)
    response.raise_for_status()
    return response.json()["data"]


def is_unregistered(result):
    return (result.get("details") or {}).get("error") == "DeviceNotRegistered"


def forget_devices(tokens):
    Device.objects.filter(expo_token__in=tokens).delete()
