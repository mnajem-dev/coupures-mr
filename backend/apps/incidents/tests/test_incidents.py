from uuid import uuid4

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geo.models import Neighborhood
from apps.incidents.models import (
    Confirmation,
    Incident,
    IncidentEvent,
    Report,
)

INCIDENTS = "/api/v1/incidents/"


# Création du quartier de test
@pytest.fixture
def neighborhood(db):
    polygon = Polygon.from_bbox((-16.0, 18.0, -15.9, 18.2))

    return Neighborhood.objects.create(
        name_fr="Tevragh Zeina",
        name_ar="تفرغ زينة",
        moughataa="Tevragh Zeina",
        city="Nouakchott",
        area=MultiPolygon(polygon, srid=4326),
        center=Point(-15.95, 18.1, srid=4326),
    )


# Création d'un citoyen
@pytest.fixture
def citizen(db):
    return User.objects.create_user(
        phone="23000001",
        full_name="Citoyen Test",
        role=User.Role.CITIZEN,
    )


# Client authentifié
@pytest.fixture
def api_client(citizen):
    client = APIClient()
    client.force_authenticate(user=citizen)
    return client


# Client public
@pytest.fixture
def public_client():
    return APIClient()


# Création d'un incident
@pytest.fixture
def incident(neighborhood):
    return Incident.objects.create(
        type="power",
        neighborhood=neighborhood,
        center=neighborhood.center,
        status=Incident.Status.REPORTED,
        severity=Incident.Severity.LOW,
        reports_count=0,
        started_at=timezone.now(),
    )


# Fonction pour créer plusieurs citoyens
def create_citizen(number):
    return User.objects.create_user(
        phone=f"2400{number:04d}",
        full_name=f"Citoyen {number}",
        role=User.Role.CITIZEN,
    )


# URL des confirmations
def confirmation_url(incident):
    return f"{INCIDENTS}{incident.pk}/confirmations/"


# Test 1 : liste publique des incidents
def test_incident_list(public_client, incident):
    response = public_client.get(INCIDENTS)

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert len(response.data["results"]) == 1
    assert response.data["results"][0]["id"] == incident.pk


# Test 2 : liste vide
@pytest.mark.django_db
def test_empty_incident_list(public_client):
    response = public_client.get(INCIDENTS)

    assert response.status_code == 200
    assert response.data["count"] == 0
    assert response.data["results"] == []


# Test 3 : filtre par type
def test_filter_by_type(public_client, incident):
    response = public_client.get(
        INCIDENTS,
        {"type": "water"},
    )

    assert response.status_code == 200
    assert response.data["count"] == 0


# Test 4 : filtre par statut
def test_filter_by_status(public_client, incident):
    response = public_client.get(
        INCIDENTS,
        {"status": "confirmed"},
    )

    assert response.status_code == 200
    assert response.data["count"] == 0


# Test 5 : filtre par quartier
def test_filter_by_neighborhood(public_client, incident, neighborhood):
    response = public_client.get(
        INCIDENTS,
        {"neighborhood": neighborhood.pk},
    )

    assert response.status_code == 200
    assert response.data["count"] == 1


# Test 6 : incidents actifs
def test_filter_active_incidents(public_client, incident):
    incident.status = Incident.Status.RESOLVED
    incident.save()

    response = public_client.get(
        INCIDENTS,
        {"active": "true"},
    )

    assert response.status_code == 200
    assert response.data["count"] == 0


# Test 7 : détail d'un incident
def test_incident_detail(public_client, incident):
    response = public_client.get(f"{INCIDENTS}{incident.pk}/")

    assert response.status_code == 200
    assert response.data["id"] == incident.pk
    assert response.data["type"] == "power"
    assert response.data["status"] == "reported"
    assert response.data["still_out_count"] == 0
    assert response.data["restored_count"] == 0
    assert response.data["my_confirmation"] is None


# Test 8 : incident introuvable
@pytest.mark.django_db
def test_incident_not_found(public_client):
    response = public_client.get(f"{INCIDENTS}999999/")

    assert response.status_code == 404


# Test 9 : nom du quartier en arabe
def test_incident_arabic(public_client, incident):
    response = public_client.get(
        f"{INCIDENTS}{incident.pk}/",
        HTTP_ACCEPT_LANGUAGE="ar",
    )

    assert response.status_code == 200
    assert response.data["neighborhood"]["name"] == "تفرغ زينة"


# Test 10 : historique des incidents
def test_incident_events(public_client, incident):
    IncidentEvent.objects.create(
        incident=incident,
        actor=None,
        from_status="reported",
        to_status="confirmed",
        note="Confirmation automatique",
    )

    response = public_client.get(f"{INCIDENTS}{incident.pk}/events/")

    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["from_status"] == "reported"
    assert response.data[0]["to_status"] == "confirmed"


# Test 11 : historique vide
def test_empty_incident_events(public_client, incident):
    response = public_client.get(f"{INCIDENTS}{incident.pk}/events/")

    assert response.status_code == 200
    assert response.data == []


# Test 12 : confirmation Moi aussi
def test_still_out_confirmation(api_client, incident):
    response = api_client.post(
        confirmation_url(incident),
        {"kind": "still_out"},
        format="json",
    )

    assert response.status_code == 201, response.data
    assert response.data["still_out_count"] == 1
    assert response.data["restored_count"] == 0
    assert response.data["my_confirmation"] == "still_out"
    assert Confirmation.objects.count() == 1


# Test 13 : confirmation C'est revenu
def test_restored_confirmation(api_client, incident):
    incident.status = Incident.Status.CONFIRMED
    incident.save()

    response = api_client.post(
        confirmation_url(incident),
        {"kind": "restored"},
        format="json",
    )

    assert response.status_code == 201, response.data
    assert response.data["restored_count"] == 1
    assert response.data["my_confirmation"] == "restored"


# Test 14 : empêcher une confirmation en double
def test_duplicate_confirmation(api_client, incident):
    url = confirmation_url(incident)

    first = api_client.post(
        url,
        {"kind": "still_out"},
        format="json",
    )

    second = api_client.post(
        url,
        {"kind": "still_out"},
        format="json",
    )

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.data["error"]["code"] == "duplicate"
    assert Confirmation.objects.count() == 1


# Test 15 : refuser un utilisateur non connecté
def test_confirmation_without_auth(public_client, incident):
    response = public_client.post(
        confirmation_url(incident),
        {"kind": "still_out"},
        format="json",
    )

    assert response.status_code == 401
    assert Confirmation.objects.count() == 0


# Test 16 : refuser un compte bloqué
def test_blocked_confirmation(api_client, citizen, incident):
    citizen.is_blocked = True
    citizen.save()

    response = api_client.post(
        confirmation_url(incident),
        {"kind": "still_out"},
        format="json",
    )

    assert response.status_code == 403
    assert response.data["error"]["code"] == "account_blocked"
    assert Confirmation.objects.count() == 0


# Test 17 : refuser un agent
def test_agent_confirmation(api_client, citizen, incident):
    citizen.role = User.Role.AGENT
    citizen.save()

    response = api_client.post(
        confirmation_url(incident),
        {"kind": "still_out"},
        format="json",
    )

    assert response.status_code == 403
    assert Confirmation.objects.count() == 0


# Test 18 : type de confirmation invalide
def test_invalid_confirmation(api_client, incident):
    response = api_client.post(
        confirmation_url(incident),
        {"kind": "incorrect"},
        format="json",
    )

    assert response.status_code == 400
    assert Confirmation.objects.count() == 0


# Test 19 : incident résolu
def test_confirmation_resolved(api_client, incident):
    incident.status = Incident.Status.RESOLVED
    incident.save()

    response = api_client.post(
        confirmation_url(incident),
        {"kind": "still_out"},
        format="json",
    )

    assert response.status_code == 409
    assert response.data["error"]["code"] == "invalid_transition"


# Test 20 : incident rejeté
def test_confirmation_rejected(api_client, incident):
    incident.status = Incident.Status.REJECTED
    incident.save()

    response = api_client.post(
        confirmation_url(incident),
        {"kind": "restored"},
        format="json",
    )

    assert response.status_code == 409
    assert response.data["error"]["code"] == "invalid_transition"


# Test 21 : confirmation automatique après 3 personnes
def test_automatic_confirmation(api_client, incident):
    for number in range(3):
        user = create_citizen(number)
        api_client.force_authenticate(user=user)

        response = api_client.post(
            confirmation_url(incident),
            {"kind": "still_out"},
            format="json",
        )

        assert response.status_code == 201, response.data

    incident.refresh_from_db()

    assert incident.status == Incident.Status.CONFIRMED
    assert response.data["still_out_count"] == 3

    assert IncidentEvent.objects.filter(
        incident=incident,
        from_status="reported",
        to_status="confirmed",
        actor=None,
    ).exists()


# Test 22 : résolution automatique après 3 rétablissements
def test_automatic_resolution(api_client, incident):
    incident.status = Incident.Status.CONFIRMED
    incident.save()

    for number in range(3):
        user = create_citizen(number)
        api_client.force_authenticate(user=user)

        response = api_client.post(
            confirmation_url(incident),
            {"kind": "restored"},
            format="json",
        )

        assert response.status_code == 201, response.data

    incident.refresh_from_db()

    assert incident.status == Incident.Status.RESOLVED
    assert incident.resolved_at is not None
    assert response.data["restored_count"] == 3


# Test 23 : gravité moyenne après 5 personnes
def test_medium_severity(api_client, incident):
    for number in range(5):
        user = create_citizen(number)
        api_client.force_authenticate(user=user)

        response = api_client.post(
            confirmation_url(incident),
            {"kind": "still_out"},
            format="json",
        )

        assert response.status_code == 201

    incident.refresh_from_db()

    assert incident.severity == Incident.Severity.MEDIUM


# Test 24 : gravité forte après 10 personnes
def test_high_severity(api_client, incident):
    for number in range(10):
        user = create_citizen(number)
        api_client.force_authenticate(user=user)

        response = api_client.post(
            confirmation_url(incident),
            {"kind": "still_out"},
            format="json",
        )

        assert response.status_code == 201

    incident.refresh_from_db()

    assert incident.severity == Incident.Severity.HIGH


# Test 25 : ne pas compter deux fois la même personne
def test_unique_participants(api_client, incident, citizen, neighborhood):
    Report.objects.create(
        client_id=uuid4(),
        user=citizen,
        type="power",
        location=neighborhood.center,
        neighborhood=neighborhood,
        incident=incident,
        status=Report.Status.ATTACHED,
        reported_at=timezone.now(),
    )

    response = api_client.post(
        confirmation_url(incident),
        {"kind": "still_out"},
        format="json",
    )

    assert response.status_code == 201

    second_user = create_citizen(2)
    api_client.force_authenticate(user=second_user)

    response = api_client.post(
        confirmation_url(incident),
        {"kind": "still_out"},
        format="json",
    )

    assert response.status_code == 201

    incident.refresh_from_db()

    assert incident.status == Incident.Status.REPORTED
