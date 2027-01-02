from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Subscription, User
from apps.geo.models import Neighborhood
from apps.incidents.models import ScheduledOutage
from apps.notifications.models import Notification
from apps.notifications.tasks import notify_subscribers

pytestmark = pytest.mark.django_db

URL = "/api/v1/scheduled-outages/"


# Création des quartiers de test
def create_neighborhood(name, longitude):
    polygon = Polygon.from_bbox((longitude, 18.0, longitude + 0.05, 18.2))

    return Neighborhood.objects.create(
        name_fr=name,
        name_ar="حي تجريبي",
        moughataa="Nouakchott",
        city="Nouakchott",
        area=MultiPolygon(polygon, srid=4326),
        center=Point(longitude + 0.025, 18.1, srid=4326),
    )


@pytest.fixture
def neighborhood():
    return create_neighborhood("Tevragh Zeina", -16.0)


@pytest.fixture
def second_neighborhood():
    return create_neighborhood("Ksar", -15.9)


@pytest.fixture
def agent():
    return User.objects.create_user(
        phone="28000001",
        full_name="Agent SOMELEC",
        role=User.Role.AGENT,
        operator=User.Operator.SOMELEC,
    )


@pytest.fixture
def citizen():
    return User.objects.create_user(
        phone="28000002",
        full_name="Citoyen Test",
        role=User.Role.CITIZEN,
    )


@pytest.fixture
def client_agent(agent):
    client = APIClient()
    client.force_authenticate(user=agent)
    return client


@pytest.fixture
def payload(neighborhood):
    start = timezone.now() + timedelta(days=2)

    return {
        "type": "power",
        "title": "Maintenance du réseau",
        "description": "Travaux électriques programmés.",
        "neighborhood_ids": [neighborhood.pk],
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=3)).isoformat(),
    }


@pytest.fixture
def outage(agent, neighborhood):
    start = timezone.now() + timedelta(days=1)

    instance = ScheduledOutage.objects.create(
        operator="somelec",
        type="power",
        title="Maintenance électrique",
        description="Intervention technique.",
        start_at=start,
        end_at=start + timedelta(hours=2),
        created_by=agent,
    )

    instance.neighborhoods.add(neighborhood)

    return instance


def subscribe(user, neighborhood, types="power"):
    return Subscription.objects.create(
        user=user,
        neighborhood=neighborhood,
        types=types,
    )


def cancel_url(outage):
    return f"{URL}{outage.pk}/cancel/"


# Exécuter la logique Celery localement dans la base de test
@pytest.fixture
def local_notifications():
    with (
        patch(
            "apps.notifications.tasks.notify_subscribers.delay",
            side_effect=notify_subscribers.run,
        ) as task,
        patch("apps.notifications.tasks.send_push.delay"),
    ):
        yield task


# Test 1 - Notification lors de la publication
def test_notification_on_publication(
    client_agent,
    citizen,
    neighborhood,
    payload,
    local_notifications,
    django_capture_on_commit_callbacks,
):
    subscribe(citizen, neighborhood)

    with django_capture_on_commit_callbacks(execute=True):
        response = client_agent.post(
            URL,
            payload,
            format="json",
        )

        assert response.status_code == 201, response.data
        local_notifications.assert_not_called()

    notification = Notification.objects.get(user=citizen)

    assert notification.kind == "scheduled_published"
    assert notification.scheduled_outage_id == response.data["id"]
    assert notification.read_at is None
    assert notification.title
    assert notification.body

    local_notifications.assert_called_once()


# Test 2 - Notification lors de l'annulation
def test_notification_on_cancellation(
    client_agent,
    citizen,
    neighborhood,
    outage,
    local_notifications,
    django_capture_on_commit_callbacks,
):
    subscribe(citizen, neighborhood)

    with django_capture_on_commit_callbacks(execute=True):
        response = client_agent.post(
            cancel_url(outage),
            {},
            format="json",
        )

        assert response.status_code == 200, response.data

    notification = Notification.objects.get(user=citizen)

    assert notification.kind == "scheduled_cancelled"
    assert notification.scheduled_outage_id == outage.pk

    outage.refresh_from_db()

    assert outage.is_cancelled is True
    local_notifications.assert_called_once()


# Test 3 - Aucun abonné
def test_no_subscriber(
    client_agent,
    payload,
    local_notifications,
    django_capture_on_commit_callbacks,
):
    with django_capture_on_commit_callbacks(execute=True):
        response = client_agent.post(
            URL,
            payload,
            format="json",
        )

        assert response.status_code == 201

    assert Notification.objects.count() == 0
    local_notifications.assert_not_called()


# Test 4 - Mauvais type d'abonnement
def test_wrong_subscription_type(
    client_agent,
    citizen,
    neighborhood,
    payload,
    local_notifications,
    django_capture_on_commit_callbacks,
):
    subscribe(citizen, neighborhood, types="water")

    with django_capture_on_commit_callbacks(execute=True):
        response = client_agent.post(
            URL,
            payload,
            format="json",
        )

        assert response.status_code == 201

    assert Notification.objects.count() == 0


# Test 5 - Abonnement aux deux types
def test_both_subscription_types(
    client_agent,
    citizen,
    neighborhood,
    payload,
    local_notifications,
    django_capture_on_commit_callbacks,
):
    subscribe(citizen, neighborhood, types="both")

    with django_capture_on_commit_callbacks(execute=True):
        response = client_agent.post(
            URL,
            payload,
            format="json",
        )

        assert response.status_code == 201

    assert (
        Notification.objects.filter(
            user=citizen,
            kind="scheduled_published",
        ).count()
        == 1
    )


# Test 6 - Utilisateur bloqué
def test_blocked_subscriber(
    client_agent,
    citizen,
    neighborhood,
    payload,
    local_notifications,
    django_capture_on_commit_callbacks,
):
    citizen.is_blocked = True
    citizen.save()

    subscribe(citizen, neighborhood)

    with django_capture_on_commit_callbacks(execute=True):
        response = client_agent.post(
            URL,
            payload,
            format="json",
        )

        assert response.status_code == 201

    assert Notification.objects.count() == 0


# Test 7 - Utilisateur inactif
def test_inactive_subscriber(
    client_agent,
    citizen,
    neighborhood,
    payload,
    local_notifications,
    django_capture_on_commit_callbacks,
):
    citizen.is_active = False
    citizen.save()

    subscribe(citizen, neighborhood)

    with django_capture_on_commit_callbacks(execute=True):
        response = client_agent.post(
            URL,
            payload,
            format="json",
        )

        assert response.status_code == 201

    assert Notification.objects.count() == 0


# Test 8 - Abonnement dans un autre quartier
def test_other_neighborhood(
    client_agent,
    citizen,
    second_neighborhood,
    payload,
    local_notifications,
    django_capture_on_commit_callbacks,
):
    subscribe(citizen, second_neighborhood)

    with django_capture_on_commit_callbacks(execute=True):
        response = client_agent.post(
            URL,
            payload,
            format="json",
        )

        assert response.status_code == 201

    assert Notification.objects.count() == 0


# Test 9 - Plusieurs quartiers sans notification en double
def test_multiple_neighborhoods_without_duplicates(
    client_agent,
    citizen,
    neighborhood,
    second_neighborhood,
    payload,
    local_notifications,
    django_capture_on_commit_callbacks,
):
    subscribe(citizen, neighborhood)
    subscribe(citizen, second_neighborhood)

    payload["neighborhood_ids"] = [
        neighborhood.pk,
        second_neighborhood.pk,
    ]

    with django_capture_on_commit_callbacks(execute=True):
        response = client_agent.post(
            URL,
            payload,
            format="json",
        )

        assert response.status_code == 201, response.data

    assert Notification.objects.filter(user=citizen).count() == 1


# Test 10 - Double annulation sans double notification
def test_double_cancellation_notification(
    client_agent,
    citizen,
    neighborhood,
    outage,
    local_notifications,
    django_capture_on_commit_callbacks,
):
    subscribe(citizen, neighborhood)

    with django_capture_on_commit_callbacks(execute=True):
        first = client_agent.post(
            cancel_url(outage),
            {},
            format="json",
        )

    with django_capture_on_commit_callbacks(execute=True):
        second = client_agent.post(
            cancel_url(outage),
            {},
            format="json",
        )

    assert first.status_code == 200
    assert second.status_code == 200

    assert (
        Notification.objects.filter(
            user=citizen,
            kind="scheduled_cancelled",
        ).count()
        == 1
    )

    local_notifications.assert_called_once()


# Test 11 - Publication suivie d'une annulation
def test_publication_then_cancellation(
    client_agent,
    citizen,
    neighborhood,
    payload,
    local_notifications,
    django_capture_on_commit_callbacks,
):
    subscribe(citizen, neighborhood)

    with django_capture_on_commit_callbacks(execute=True):
        creation = client_agent.post(
            URL,
            payload,
            format="json",
        )

    assert creation.status_code == 201, creation.data

    outage = ScheduledOutage.objects.get(pk=creation.data["id"])

    with django_capture_on_commit_callbacks(execute=True):
        cancellation = client_agent.post(
            cancel_url(outage),
            {},
            format="json",
        )

    assert cancellation.status_code == 200

    notifications = Notification.objects.filter(user=citizen)

    assert notifications.count() == 2

    assert set(notifications.values_list("kind", flat=True)) == {
        "scheduled_published",
        "scheduled_cancelled",
    }


# Test 12 - Une création invalide ne produit aucune notification
def test_invalid_creation_without_notification(
    client_agent,
    citizen,
    neighborhood,
    payload,
    local_notifications,
    django_capture_on_commit_callbacks,
):
    subscribe(citizen, neighborhood)

    payload["end_at"] = payload["start_at"]

    with django_capture_on_commit_callbacks(execute=True):
        response = client_agent.post(
            URL,
            payload,
            format="json",
        )

    assert response.status_code == 400
    assert ScheduledOutage.objects.count() == 0
    assert Notification.objects.count() == 0

    local_notifications.assert_not_called()
