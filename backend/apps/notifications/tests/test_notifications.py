"""Notifications : qui est prévenu, quel texte, envoi à Expo et routes 36 à 38."""

from datetime import UTC, datetime, timedelta

import pytest
import requests
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from rest_framework.test import APIClient

from apps.accounts.models import Device, Subscription, User
from apps.geo.models import Neighborhood
from apps.incidents.models import Confirmation, Incident, IncidentEvent, ScheduledOutage
from apps.notifications import tasks
from apps.notifications.models import Notification
from config.celery import app as celery_app

START = datetime(2026, 12, 24, 20, 1, tzinfo=UTC)
URL = "/api/v1/notifications/"


class FakeExpo:
    """Remplace requests.post : garde les envois et répond comme Expo."""

    def __init__(self):
        self.sent, self.gone, self.gone_later = [], set(), set()

    def post(self, url, json, timeout):
        response = requests.Response()
        response.status_code = 200
        if url.endswith("/send"):
            self.sent.append(json)
            data = [self.result(m["to"], self.gone) | {"id": f"ticket {m['to']}"} for m in json]
        else:
            data = {ticket: self.result(ticket.removeprefix("ticket "), self.gone_later) for ticket in json["ids"]}
        response.json = lambda: {"data": data}
        return response

    def result(self, token, gone):
        return {"status": "error", "details": {"error": "DeviceNotRegistered"}} if token in gone else {"status": "ok"}


@pytest.fixture
def expo(monkeypatch):
    """Exécute les tâches tout de suite, sans Redis ni Expo."""
    fake = FakeExpo()
    monkeypatch.setattr(tasks.requests, "post", fake.post)
    monkeypatch.setattr(celery_app.conf, "task_always_eager", True)
    monkeypatch.setattr(celery_app.conf, "task_eager_propagates", True)
    return fake


def make_neighborhood(name_fr, name_ar):
    return Neighborhood.objects.create(
        name_fr=name_fr,
        name_ar=name_ar,
        moughataa=name_fr,
        city="Nouakchott",
        area=MultiPolygon(Polygon.from_bbox((-16.0, 18.0, -15.9, 18.2)), srid=4326),
        center=Point(-15.95, 18.1, srid=4326),
    )


@pytest.fixture
def neighborhood(db):
    return make_neighborhood("Tevragh Zeina", "تفرغ زينة")


@pytest.fixture
def incident(neighborhood):
    return Incident.objects.create(
        type="power", neighborhood=neighborhood, center=neighborhood.center, status="confirmed", started_at=START
    )


@pytest.fixture
def subscriber(neighborhood):
    """Crée un abonné avec un téléphone."""

    def create(types="both", notify_end=True, place=neighborhood, **fields):
        number = 22000001 + User.objects.count()
        user = User.objects.create_user(phone=str(number), full_name="Abonné", **fields)
        Subscription.objects.create(user=user, neighborhood=place, types=types, notify_end=notify_end)
        Device.objects.create(user=user, expo_token=f"token-{number}", platform="android")
        return user

    return create


@pytest.fixture
def outage(neighborhood):
    agent = User.objects.create_user(phone="33000001", full_name="Agent", role="agent", operator="somelec")
    outage = ScheduledOutage.objects.create(
        operator="somelec",
        type="power",
        title="Travaux",
        start_at=START,
        end_at=START + timedelta(hours=4),
        created_by=agent,
    )
    outage.neighborhoods.add(neighborhood)
    return outage


@pytest.fixture
def client_for():
    def create(user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    return create


def test_confirmed_incident_message(expo, incident, subscriber):
    user = subscriber()
    for number in range(6):
        voter = User.objects.create_user(phone=str(44000001 + number), full_name="Voisin")
        Confirmation.objects.create(incident=incident, user=voter, kind="still_out")

    tasks.notify_subscribers("incident_confirmed", incident.pk)

    notification = Notification.objects.get()
    assert (notification.user, notification.incident) == (user, incident)
    assert notification.title == "Coupure d’électricité à Tevragh Zeina"
    assert notification.body == "6 personnes signalent une coupure depuis 20 h 01."
    [[message]] = expo.sent
    assert (message["to"], message["title"]) == (user.devices.get().expo_token, notification.title)
    assert message["data"] == {
        "notification_id": notification.pk,
        "kind": "incident_confirmed",
        "incident_id": incident.pk,
        "scheduled_outage_id": None,
    }


def test_message_in_arabic(expo, incident, subscriber):
    subscriber(language="ar")
    Incident.objects.update(status="resolved", resolved_at=START + timedelta(hours=2))

    tasks.notify_subscribers("incident_resolved", incident.pk)

    notification = Notification.objects.get()
    assert notification.title == "انتهاء انقطاع الكهرباء في تفرغ زينة"
    assert notification.body == "دام الانقطاع من 20:01 إلى 22:01."


@pytest.mark.parametrize(
    ("kind", "options", "notified"),
    [
        ("incident_confirmed", {"types": "power"}, True),
        ("incident_confirmed", {"types": "water"}, False),
        ("incident_confirmed", {"notify_end": False}, True),
        ("incident_resolved", {"notify_end": True}, True),
        ("incident_resolved", {"notify_end": False}, False),
        ("incident_confirmed", {"is_blocked": True}, False),
        ("incident_confirmed", {"is_active": False}, False),
    ],
)
def test_who_is_notified(expo, incident, subscriber, kind, options, notified):
    subscriber(**options)

    tasks.notify_subscribers(kind, incident.pk)

    assert Notification.objects.exists() is notified
    assert bool(expo.sent) is notified


def test_other_neighborhood_is_not_notified(expo, incident, subscriber):
    subscriber(place=make_neighborhood("Ksar", "لكصر"))

    tasks.notify_subscribers("incident_confirmed", incident.pk)

    assert not Notification.objects.exists()


def test_same_task_twice_notifies_once(expo, incident, subscriber):
    subscriber()
    tasks.notify_subscribers("incident_confirmed", incident.pk)
    tasks.notify_subscribers("incident_confirmed", incident.pk)

    assert Notification.objects.count() == len(expo.sent) == 1


@pytest.mark.parametrize(
    ("status", "kinds"),
    [
        ("confirmed", ["incident_confirmed"]),
        ("in_progress", []),
        ("resolved", ["incident_resolved"]),
        ("rejected", []),
    ],
)
def test_status_change_notifies(expo, incident, subscriber, django_capture_on_commit_callbacks, status, kinds):
    subscriber()
    with django_capture_on_commit_callbacks(execute=True):
        IncidentEvent.objects.create(incident=incident, to_status=status)

    assert list(Notification.objects.values_list("kind", flat=True)) == kinds


def test_no_task_without_subscriber(incident, monkeypatch, django_capture_on_commit_callbacks):
    monkeypatch.setattr(tasks.notify_subscribers, "delay", lambda *args: pytest.fail("tâche inutile"))
    with django_capture_on_commit_callbacks(execute=True):
        IncidentEvent.objects.create(incident=incident, to_status="confirmed")


@pytest.mark.parametrize(
    ("kind", "title", "body"),
    [
        (
            "scheduled_published",
            "Coupure d’électricité prévue à Tevragh Zeina",
            "Du 24/12 à 20 h 01 au 25/12 à 00 h 01.",
        ),
        (
            "scheduled_cancelled",
            "Coupure d’électricité annulée à Tevragh Zeina",
            "La coupure prévue du 24/12 à 20 h 01 au 25/12 à 00 h 01 n’aura pas lieu.",
        ),
    ],
)
def test_scheduled_outage(expo, outage, subscriber, django_capture_on_commit_callbacks, kind, title, body):
    user = subscriber()
    ksar = make_neighborhood("Ksar", "لكصر")
    outage.neighborhoods.add(ksar)
    Subscription.objects.create(user=user, neighborhood=ksar)

    with django_capture_on_commit_callbacks(execute=True):
        tasks.notify(kind, scheduled_outage=outage)

    notification = Notification.objects.get()  # une seule, malgré deux quartiers
    assert (notification.title, notification.body) == (title, body)
    assert notification.scheduled_outage == outage


def test_expo_batches_of_100(expo, incident, subscriber):
    user = subscriber()
    Device.objects.bulk_create(Device(user=user, expo_token=f"d{n}", platform="ios") for n in range(149))

    tasks.notify_subscribers("incident_confirmed", incident.pk)

    assert [len(batch) for batch in expo.sent] == [100, 50]


def test_unregistered_devices_are_deleted(expo, incident, subscriber):
    refused, uninstalled, working = (subscriber().devices.get() for _ in range(3))
    expo.gone.add(refused.expo_token)
    expo.gone_later.add(uninstalled.expo_token)

    tasks.notify_subscribers("incident_confirmed", incident.pk)

    assert list(Device.objects.all()) == [working]


@pytest.fixture
def inbox(incident, subscriber):
    user, other = subscriber(), subscriber()
    fields = {"kind": "incident_confirmed", "incident": incident, "title": "Titre", "body": "Texte"}
    mine = [Notification.objects.create(user=user, **fields) for _ in range(2)]
    return user, mine, Notification.objects.create(user=other, **fields)


def test_list_and_read(client_for, inbox):
    user, (old, new), _ = inbox
    client = client_for(user)

    page = client.get(URL).json()
    assert [item["id"] for item in page["results"]] == [new.pk, old.pk]
    assert set(page["results"][0]) == {
        "id", "kind", "incident_id", "scheduled_outage_id", "title", "body", "sent_at", "read_at",
    }  # fmt: skip

    assert client.post(f"{URL}{old.pk}/read/").status_code == 204
    old.refresh_from_db()
    first_read = old.read_at
    assert client.post(f"{URL}{old.pk}/read/").status_code == 204
    old.refresh_from_db()
    assert old.read_at == first_read is not None
    assert [item["id"] for item in client.get(URL, {"unread": "true"}).json()["results"]] == [new.pk]
    assert client.get(URL).json()["count"] == 2


def test_read_all_only_mine(client_for, inbox):
    user, _, other = inbox

    assert client_for(user).post(f"{URL}read-all/").status_code == 204
    assert list(Notification.objects.filter(read_at=None)) == [other]


def test_errors(client_for, inbox):
    user, _, other = inbox
    client = client_for(user)

    assert APIClient().get(URL).status_code == 401
    assert client.post(f"{URL}{other.pk}/read/").status_code == 404
    assert client.get(URL, {"unread": "peut-être"}).json()["error"]["code"] == "validation_error"
    user.is_blocked = True
    assert client.get(URL).json()["error"]["code"] == "account_blocked"
