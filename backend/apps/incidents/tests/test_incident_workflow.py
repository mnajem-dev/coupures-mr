from uuid import uuid4

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geo.models import Neighborhood
from apps.incidents.models import Incident, IncidentEvent, Report

pytestmark = pytest.mark.django_db

REPORTS_URL = "/api/v1/reports/"
INCIDENTS_URL = "/api/v1/incidents/"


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


def create_citizen(number):
    return User.objects.create_user(
        phone=f"2900{number:04d}",
        full_name=f"Citoyen {number}",
        role=User.Role.CITIZEN,
    )


@pytest.fixture
def agent():
    return User.objects.create_user(
        phone="29009999",
        full_name="Agent SOMELEC",
        role=User.Role.AGENT,
        operator=User.Operator.SOMELEC,
    )


@pytest.fixture
def moderator():
    return User.objects.create_user(
        phone="29009998",
        full_name="Modérateur Test",
        role=User.Role.MODERATOR,
    )


def authenticated_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def send_report(user, neighborhood, outage_type="power"):
    return authenticated_client(user).post(
        REPORTS_URL,
        {
            "client_id": str(uuid4()),
            "type": outage_type,
            "neighborhood_id": neighborhood.pk,
            "comment": "Coupure constatée",
            "reported_at": timezone.now().isoformat(),
        },
        format="json",
    )


def change_status(user, incident, new_status):
    return authenticated_client(user).patch(
        f"{INCIDENTS_URL}{incident.pk}/status/",
        {
            "status": new_status,
            "note": "Intervention technique",
        },
        format="json",
    )


def send_confirmation(user, incident, kind):
    return authenticated_client(user).post(
        f"{INCIDENTS_URL}{incident.pk}/confirmations/",
        {"kind": kind},
        format="json",
    )


# Test 1 - Signalement vers création d'un incident
def test_report_creates_incident(neighborhood):
    citizen = create_citizen(1)

    response = send_report(citizen, neighborhood)

    assert response.status_code == 201, response.data

    assert Report.objects.count() == 1
    assert Incident.objects.count() == 1

    incident = Incident.objects.get()
    report = Report.objects.get()

    assert report.incident_id == incident.pk
    assert report.status == Report.Status.ATTACHED
    assert incident.status == Incident.Status.REPORTED
    assert incident.reports_count == 1


# Test 2 - Regroupement de deux citoyens
def test_two_reports_same_incident(neighborhood):
    first = create_citizen(1)
    second = create_citizen(2)

    response1 = send_report(first, neighborhood)
    response2 = send_report(second, neighborhood)

    assert response1.status_code == 201
    assert response2.status_code == 201

    assert Report.objects.count() == 2
    assert Incident.objects.count() == 1

    incident = Incident.objects.get()

    assert incident.reports_count == 2
    assert incident.status == Incident.Status.REPORTED


# Test 3 - Confirmation automatique avec trois citoyens
def test_three_citizens_confirm_incident(neighborhood):
    for number in range(1, 4):
        citizen = create_citizen(number)

        response = send_report(citizen, neighborhood)

        assert response.status_code == 201

    assert Incident.objects.count() == 1

    incident = Incident.objects.get()

    assert incident.reports_count == 3
    assert incident.status == Incident.Status.CONFIRMED

    assert IncidentEvent.objects.filter(
        incident=incident,
        from_status=Incident.Status.REPORTED,
        to_status=Incident.Status.CONFIRMED,
    ).exists()


# Test 4 - Un seul citoyen ne confirme pas seul un incident
def test_same_citizen_cannot_confirm_alone(neighborhood):
    citizen = create_citizen(1)

    for _ in range(3):
        response = send_report(citizen, neighborhood)

        assert response.status_code == 201

    incident = Incident.objects.get()

    assert incident.reports_count == 3
    assert incident.status == Incident.Status.REPORTED


# Test 5 - Séparation entre l'eau et l'électricité
def test_different_outage_types(neighborhood):
    citizen = create_citizen(1)

    power = send_report(citizen, neighborhood, "power")
    water = send_report(citizen, neighborhood, "water")

    assert power.status_code == 201
    assert water.status_code == 201

    assert Incident.objects.count() == 2

    assert Incident.objects.filter(type="power").count() == 1
    assert Incident.objects.filter(type="water").count() == 1


# Test 6 - Signalement et confirmations citoyennes
def test_report_then_confirmations(neighborhood):
    first = create_citizen(1)
    second = create_citizen(2)
    third = create_citizen(3)

    response = send_report(first, neighborhood)

    assert response.status_code == 201

    incident = Incident.objects.get()

    confirmation1 = send_confirmation(
        second,
        incident,
        "still_out",
    )

    confirmation2 = send_confirmation(
        third,
        incident,
        "still_out",
    )

    assert confirmation1.status_code == 201
    assert confirmation2.status_code == 201

    incident.refresh_from_db()

    assert incident.status == Incident.Status.CONFIRMED
    assert incident.reports_count == 1
    assert confirmation2.data["still_out_count"] == 2


# Test 7 - Parcours complet avec intervention d'un agent
def test_complete_incident_lifecycle(neighborhood, agent):
    for number in range(1, 4):
        citizen = create_citizen(number)

        response = send_report(citizen, neighborhood)

        assert response.status_code == 201

    incident = Incident.objects.get()

    assert incident.status == Incident.Status.CONFIRMED

    intervention = change_status(
        agent,
        incident,
        "in_progress",
    )

    assert intervention.status_code == 200, intervention.data

    incident.refresh_from_db()

    assert incident.status == Incident.Status.IN_PROGRESS
    assert incident.assigned_agent == agent

    resolution = change_status(
        agent,
        incident,
        "resolved",
    )

    assert resolution.status_code == 200, resolution.data

    incident.refresh_from_db()

    assert incident.status == Incident.Status.RESOLVED
    assert incident.resolved_at is not None

    transitions = list(incident.events.order_by("created_at", "id").values_list("to_status", flat=True))

    assert transitions[-3:] == [
        "confirmed",
        "in_progress",
        "resolved",
    ]


# Test 8 - Résolution automatique par les citoyens
def test_automatic_restoration_workflow(neighborhood):
    for number in range(1, 4):
        citizen = create_citizen(number)

        response = send_report(citizen, neighborhood)

        assert response.status_code == 201

    incident = Incident.objects.get()

    assert incident.status == Incident.Status.CONFIRMED

    for number in range(4, 7):
        citizen = create_citizen(number)

        response = send_confirmation(
            citizen,
            incident,
            "restored",
        )

        assert response.status_code == 201

    incident.refresh_from_db()

    assert incident.status == Incident.Status.RESOLVED
    assert incident.resolved_at is not None


# Test 9 - Nouveau signalement après résolution
def test_new_report_after_resolution(neighborhood, agent):
    for number in range(1, 4):
        citizen = create_citizen(number)

        response = send_report(citizen, neighborhood)

        assert response.status_code == 201

    incident = Incident.objects.get()

    assert (
        change_status(
            agent,
            incident,
            "in_progress",
        ).status_code
        == 200
    )

    assert (
        change_status(
            agent,
            incident,
            "resolved",
        ).status_code
        == 200
    )

    new_citizen = create_citizen(4)

    response = send_report(new_citizen, neighborhood)

    assert response.status_code == 201
    assert Incident.objects.count() == 2

    incident.refresh_from_db()

    assert incident.status == Incident.Status.RESOLVED

    new_incident = Incident.objects.exclude(pk=incident.pk).get()

    assert new_incident.status == Incident.Status.REPORTED
    assert new_incident.reports_count == 1


# Test 10 - Rejet puis vérification du compteur
def test_report_rejection_workflow(neighborhood, moderator):
    first = create_citizen(1)
    second = create_citizen(2)

    assert send_report(first, neighborhood).status_code == 201
    assert send_report(second, neighborhood).status_code == 201

    incident = Incident.objects.get()

    assert incident.reports_count == 2

    report = Report.objects.get(user=first)

    response = authenticated_client(moderator).post(
        f"/api/v1/moderation/reports/{report.pk}/reject/",
        {"reason": "Signalement incorrect"},
        format="json",
    )

    assert response.status_code == 200, response.data

    incident.refresh_from_db()
    report.refresh_from_db()

    assert incident.reports_count == 1
    assert report.status == Report.Status.REJECTED
    assert response.data["author"]["reliability"] == 0.9


# Test 11 - Blocage puis tentative de signalement
def test_blocked_citizen_workflow(neighborhood, moderator):
    citizen = create_citizen(1)

    response = authenticated_client(moderator).post(
        f"/api/v1/moderation/users/{citizen.pk}/block/",
        {"reason": "Abus répétés"},
        format="json",
    )

    assert response.status_code == 200

    citizen.refresh_from_db()

    assert citizen.is_blocked is True

    report = send_report(citizen, neighborhood)

    assert report.status_code == 403
    assert report.data["error"]["code"] == "account_blocked"

    assert Report.objects.count() == 0
    assert Incident.objects.count() == 0


# Test 12 - Vérification de la gravité moyenne
def test_medium_severity_workflow(neighborhood):
    for number in range(1, 6):
        citizen = create_citizen(number)

        response = send_report(citizen, neighborhood)

        assert response.status_code == 201

    incident = Incident.objects.get()

    assert incident.reports_count == 5
    assert incident.severity == Incident.Severity.MEDIUM


# Test 13 - Vérification de la gravité élevée
def test_high_severity_workflow(neighborhood):
    for number in range(1, 11):
        citizen = create_citizen(number)

        response = send_report(citizen, neighborhood)

        assert response.status_code == 201

    incident = Incident.objects.get()

    assert incident.reports_count == 10
    assert incident.severity == Incident.Severity.HIGH


# Test 14 - Consultation de l'historique après confirmation
def test_incident_history_workflow(neighborhood):
    for number in range(1, 4):
        citizen = create_citizen(number)

        response = send_report(citizen, neighborhood)

        assert response.status_code == 201

    incident = Incident.objects.get()

    response = APIClient().get(f"{INCIDENTS_URL}{incident.pk}/events/")

    assert response.status_code == 200
    assert len(response.data) >= 1

    assert response.data[-1]["to_status"] == "confirmed"


# Test 15 - Tentative de confirmation après résolution
def test_confirmation_after_resolution(neighborhood, agent):
    for number in range(1, 4):
        citizen = create_citizen(number)

        response = send_report(citizen, neighborhood)

        assert response.status_code == 201

    incident = Incident.objects.get()

    assert (
        change_status(
            agent,
            incident,
            "in_progress",
        ).status_code
        == 200
    )

    assert (
        change_status(
            agent,
            incident,
            "resolved",
        ).status_code
        == 200
    )

    citizen = create_citizen(5)

    response = send_confirmation(
        citizen,
        incident,
        "still_out",
    )

    assert response.status_code == 409
    assert response.data["error"]["code"] == "invalid_transition"


# Test 16 - Vérifier le seuil configurable de confirmation
def test_configurable_confirmation_threshold(
    neighborhood,
    settings,
):
    settings.CONFIRMATION_THRESHOLD = 4

    for number in range(1, 4):
        citizen = create_citizen(number)

        response = send_report(citizen, neighborhood)

        assert response.status_code == 201

    incident = Incident.objects.get()

    # Trois citoyens ne suffisent plus
    assert incident.status == Incident.Status.REPORTED
    assert incident.reports_count == 3

    fourth = create_citizen(4)

    response = send_report(fourth, neighborhood)

    assert response.status_code == 201

    incident.refresh_from_db()

    # Quatre citoyens permettent la confirmation
    assert incident.status == Incident.Status.CONFIRMED
    assert incident.reports_count == 4


# Test 17 - Vérifier un seuil inférieur à trois
def test_lower_confirmation_threshold(
    neighborhood,
    settings,
):
    settings.CONFIRMATION_THRESHOLD = 2

    first = create_citizen(1)
    second = create_citizen(2)

    response1 = send_report(first, neighborhood)

    assert response1.status_code == 201

    incident = Incident.objects.get()

    assert incident.status == Incident.Status.REPORTED

    response2 = send_report(second, neighborhood)

    assert response2.status_code == 201

    incident.refresh_from_db()

    assert incident.status == Incident.Status.CONFIRMED
    assert incident.reports_count == 2


# Test 18 - Vérifier le seuil de rétablissement configurable
def test_configurable_restoration_threshold(
    neighborhood,
    settings,
):
    settings.INCIDENT_RESTORATION_THRESHOLD = 2

    for number in range(1, 4):
        citizen = create_citizen(number)

        response = send_report(citizen, neighborhood)

        assert response.status_code == 201

    incident = Incident.objects.get()

    assert incident.status == Incident.Status.CONFIRMED

    first = create_citizen(4)
    second = create_citizen(5)

    response1 = send_confirmation(
        first,
        incident,
        "restored",
    )

    assert response1.status_code == 201

    incident.refresh_from_db()

    assert incident.status == Incident.Status.CONFIRMED

    response2 = send_confirmation(
        second,
        incident,
        "restored",
    )

    assert response2.status_code == 201

    incident.refresh_from_db()

    assert incident.status == Incident.Status.RESOLVED
    assert incident.resolved_at is not None
