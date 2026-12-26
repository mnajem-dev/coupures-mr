from unittest.mock import patch

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geo.models import Neighborhood
from apps.incidents.models import Incident, IncidentEvent, OutageType

pytestmark = pytest.mark.django_db


@pytest.fixture
def neighborhood():
    polygon = Polygon.from_bbox((-16.0, 18.0, -15.9, 18.2))

    return Neighborhood.objects.create(
        name_fr="Tevragh Zeina",
        name_ar="تفرغ زينة",
        moughataa="Tevragh Zeina",
        city="Nouakchott",
        area=MultiPolygon(polygon, srid=4326),
        center=Point(-15.95, 18.1, srid=4326),
    )


@pytest.fixture
def incident(neighborhood):
    return Incident.objects.create(
        type=OutageType.POWER,
        neighborhood=neighborhood,
        center=neighborhood.center,
        status=Incident.Status.CONFIRMED,
        reports_count=3,
        started_at=timezone.now(),
    )


@pytest.fixture
def agent():
    return User.objects.create_user(
        phone="25000001",
        full_name="Agent SOMELEC",
        role=User.Role.AGENT,
        operator=User.Operator.SOMELEC,
    )


@pytest.fixture
def moderator():
    return User.objects.create_user(
        phone="25000002",
        full_name="Modérateur Test",
        role=User.Role.MODERATOR,
    )


@pytest.fixture
def admin():
    return User.objects.create_user(
        phone="25000003",
        full_name="Administrateur Test",
        role=User.Role.ADMIN,
    )


@pytest.fixture
def citizen():
    return User.objects.create_user(
        phone="25000004",
        full_name="Citoyen Test",
        role=User.Role.CITIZEN,
    )


def status_url(incident):
    return f"/api/v1/incidents/{incident.pk}/status/"


def authenticated_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def change_status(user, incident, new_status, note=""):
    client = authenticated_client(user)

    return client.patch(
        status_url(incident),
        {
            "status": new_status,
            "note": note,
        },
        format="json",
    )


# Test 1 - Prise en charge par un agent
def test_agent_take_incident(agent, incident):
    response = change_status(
        agent,
        incident,
        "in_progress",
        "Équipe envoyée.",
    )

    assert response.status_code == 200, response.data

    incident.refresh_from_db()

    assert incident.status == Incident.Status.IN_PROGRESS
    assert incident.assigned_agent == agent
    assert response.data["status"] == "in_progress"


# Test 2 - Résolution par un agent
def test_agent_resolve_incident(agent, incident):
    incident.status = Incident.Status.IN_PROGRESS
    incident.assigned_agent = agent
    incident.save()

    response = change_status(
        agent,
        incident,
        "resolved",
        "Électricité rétablie.",
    )

    assert response.status_code == 200, response.data

    incident.refresh_from_db()

    assert incident.status == Incident.Status.RESOLVED
    assert incident.resolved_at is not None


# Test 3 - Rejet par un modérateur
def test_moderator_reject_incident(moderator, incident):
    response = change_status(
        moderator,
        incident,
        "rejected",
        "Fausse alerte.",
    )

    assert response.status_code == 200, response.data

    incident.refresh_from_db()

    assert incident.status == Incident.Status.REJECTED


# Test 4 - Prise en charge par un administrateur
def test_admin_take_incident(admin, incident):
    response = change_status(admin, incident, "in_progress")

    assert response.status_code == 200, response.data

    incident.refresh_from_db()

    assert incident.status == Incident.Status.IN_PROGRESS


# Test 5 - Rejet par un administrateur
def test_admin_reject_incident(admin, incident):
    response = change_status(admin, incident, "rejected")

    assert response.status_code == 200, response.data

    incident.refresh_from_db()

    assert incident.status == Incident.Status.REJECTED


# Test 6 - Refuser un citoyen
def test_citizen_forbidden(citizen, incident):
    response = change_status(citizen, incident, "in_progress")

    assert response.status_code == 403

    incident.refresh_from_db()

    assert incident.status == Incident.Status.CONFIRMED
    assert not incident.events.exists()


# Test 7 - Refuser un utilisateur non connecté
def test_unauthenticated_user(incident):
    client = APIClient()

    response = client.patch(
        status_url(incident),
        {"status": "in_progress"},
        format="json",
    )

    assert response.status_code == 401
    assert not incident.events.exists()


# Test 8 - Refuser un compte bloqué
def test_blocked_agent(agent, incident):
    agent.is_blocked = True
    agent.save()

    response = change_status(agent, incident, "in_progress")

    assert response.status_code == 403
    assert response.data["error"]["code"] == "account_blocked"
    assert not incident.events.exists()


# Test 9 - Refuser un agent du mauvais opérateur
def test_wrong_operator(agent, incident):
    agent.operator = User.Operator.SNDE
    agent.save()

    response = change_status(agent, incident, "in_progress")

    assert response.status_code == 403
    assert response.data["error"]["code"] == "forbidden"
    assert not incident.events.exists()


# Test 10 - Autoriser SNDE sur une coupure d'eau
def test_water_operator(agent, incident):
    agent.operator = User.Operator.SNDE
    agent.save()

    incident.type = OutageType.WATER
    incident.save()

    response = change_status(agent, incident, "in_progress")

    assert response.status_code == 200, response.data


# Test 11 - Un agent ne peut pas rejeter
def test_agent_cannot_reject(agent, incident):
    response = change_status(agent, incident, "rejected")

    assert response.status_code == 403
    assert not incident.events.exists()


# Test 12 - Un modérateur ne peut pas prendre en charge
def test_moderator_cannot_take_incident(moderator, incident):
    response = change_status(moderator, incident, "in_progress")

    assert response.status_code == 403
    assert not incident.events.exists()


# Test 13 - Transition interdite
def test_invalid_transition(agent, incident):
    incident.status = Incident.Status.REPORTED
    incident.save()

    response = change_status(agent, incident, "in_progress")

    assert response.status_code == 409
    assert response.data["error"]["code"] == "invalid_transition"

    incident.refresh_from_db()

    assert incident.status == Incident.Status.REPORTED
    assert not incident.events.exists()


# Test 14 - Incident déjà résolu
def test_resolved_incident(agent, incident):
    incident.status = Incident.Status.RESOLVED
    incident.resolved_at = timezone.now()
    incident.save()

    response = change_status(agent, incident, "in_progress")

    assert response.status_code == 409
    assert not incident.events.exists()


# Test 15 - Incident déjà rejeté
def test_rejected_incident(agent, incident):
    incident.status = Incident.Status.REJECTED
    incident.save()

    response = change_status(agent, incident, "in_progress")

    assert response.status_code == 409
    assert not incident.events.exists()


# Test 16 - Même statut
def test_same_status(agent, incident):
    response = change_status(agent, incident, "confirmed")

    assert response.status_code == 409
    assert not incident.events.exists()


# Test 17 - Statut inconnu
def test_unknown_status(agent, incident):
    response = change_status(agent, incident, "unknown")

    assert response.status_code == 400
    assert not incident.events.exists()


# Test 18 - Note trop longue
def test_long_note(agent, incident):
    response = change_status(
        agent,
        incident,
        "in_progress",
        "a" * 281,
    )

    assert response.status_code == 400
    assert not incident.events.exists()


# Test 19 - Statut obligatoire
def test_missing_status(agent, incident):
    client = authenticated_client(agent)

    response = client.patch(
        status_url(incident),
        {"note": "Test"},
        format="json",
    )

    assert response.status_code == 400
    assert not incident.events.exists()


# Test 20 - Incident introuvable
def test_incident_not_found(agent):
    client = authenticated_client(agent)

    response = client.patch(
        "/api/v1/incidents/999999/status/",
        {"status": "in_progress"},
        format="json",
    )

    assert response.status_code == 404


# Test 21 - Enregistrement de l'historique
def test_incident_event_created(agent, incident):
    response = change_status(
        agent,
        incident,
        "in_progress",
        "Intervention commencée.",
    )

    assert response.status_code == 200

    event = IncidentEvent.objects.get(incident=incident)

    assert event.actor == agent
    assert event.from_status == Incident.Status.CONFIRMED
    assert event.to_status == Incident.Status.IN_PROGRESS
    assert event.note == "Intervention commencée."


# Test 22 - Historique de deux changements
def test_multiple_status_events(agent, incident):
    first = change_status(agent, incident, "in_progress")
    second = change_status(agent, incident, "resolved")

    assert first.status_code == 200
    assert second.status_code == 200

    events = incident.events.order_by("created_at", "id")

    assert events.count() == 2
    assert events[0].to_status == "in_progress"
    assert events[1].to_status == "resolved"


# Test 23 - Confirmation réservée au mécanisme automatique
def test_manual_confirmation_forbidden(admin, incident):
    incident.status = Incident.Status.REPORTED
    incident.save()

    response = change_status(admin, incident, "confirmed")

    assert response.status_code == 409
    assert not incident.events.exists()


# Test 24 - Résolution directe réservée au mécanisme automatique
def test_direct_resolution_forbidden(agent, incident):
    response = change_status(agent, incident, "resolved")

    assert response.status_code == 409
    assert not incident.events.exists()


# Test 25 - Envoi de la mise à jour en temps réel
def test_broadcast_updated(
    agent,
    incident,
    django_capture_on_commit_callbacks,
):
    with patch("apps.incidents.status_views.broadcast") as broadcast:
        with django_capture_on_commit_callbacks(execute=True):
            response = change_status(agent, incident, "in_progress")

            assert response.status_code == 200
            broadcast.assert_not_called()

        broadcast.assert_called_once()

        event, data = broadcast.call_args.args

        assert event == "incident.updated"
        assert data["id"] == incident.id
        assert data["status"] == "in_progress"


# Test 26 - Envoi de la résolution en temps réel
def test_broadcast_resolved(
    agent,
    incident,
    django_capture_on_commit_callbacks,
):
    incident.status = Incident.Status.IN_PROGRESS
    incident.assigned_agent = agent
    incident.save()

    with patch("apps.incidents.status_views.broadcast") as broadcast:
        with django_capture_on_commit_callbacks(execute=True):
            response = change_status(agent, incident, "resolved")

            assert response.status_code == 200

        broadcast.assert_called_once()

        event, data = broadcast.call_args.args

        assert event == "incident.resolved"
        assert data["status"] == "resolved"


# Test 27 - Retrait de la carte après rejet
def test_broadcast_rejected(
    moderator,
    incident,
    django_capture_on_commit_callbacks,
):
    with patch("apps.incidents.status_views.broadcast") as broadcast:
        with django_capture_on_commit_callbacks(execute=True):
            response = change_status(moderator, incident, "rejected")

            assert response.status_code == 200

        broadcast.assert_called_once()

        event, data = broadcast.call_args.args

        assert event == "incident.resolved"
        assert data["status"] == "rejected"
