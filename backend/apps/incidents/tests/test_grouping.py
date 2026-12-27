"""Regroupement des signalements : règles du contrat, « Cycle de vie d'un incident »."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geo.models import Neighborhood
from apps.incidents import grouping
from apps.incidents.grouping import attach_report
from apps.incidents.models import Confirmation, Incident, IncidentEvent, Report, ScheduledOutage

LAT, LNG = 18.1, -15.95
METER = 1 / 111_195  # un mètre vers le nord, en degrés


@pytest.fixture
def neighborhood(db):
    return Neighborhood.objects.create(
        name_fr="Quartier Test",
        name_ar="حي تجريبي",
        moughataa="Test",
        city="Nouakchott",
        area=MultiPolygon(Polygon.from_bbox((-16.0, 18.0, -15.9, 18.2)), srid=4326),
        center=Point(LNG, LAT, srid=4326),
    )


@pytest.fixture
def now():
    return timezone.now()


@pytest.fixture
def report(neighborhood, now):
    """Crée un signalement, d'un nouveau citoyen par défaut, sans le regrouper."""

    def create(meters=0, minutes=0, user=None, type="power"):
        user = user or User.objects.create_user(phone=str(22000001 + User.objects.count()), full_name="Citoyen")
        return Report.objects.create(
            client_id=uuid4(),
            user=user,
            type=type,
            location=Point(LNG, LAT + meters * METER, srid=4326),
            neighborhood=neighborhood,
            reported_at=now + timedelta(minutes=minutes),
        )

    return create


def test_first_report_creates_incident(report, neighborhood, now):
    first = report()
    incident = attach_report(first)

    first.refresh_from_db()
    incident.refresh_from_db()
    assert (first.status, first.incident) == ("attached", incident)
    assert (incident.type, incident.status, incident.severity) == ("power", "reported", "low")
    assert (incident.neighborhood, incident.reports_count, incident.started_at) == (neighborhood, 1, now)


@pytest.mark.parametrize(
    ("other", "same_incident"),
    [
        ({"meters": 490}, True),
        ({"meters": 510}, False),
        ({"minutes": 119}, True),
        ({"minutes": 120}, False),
        ({"minutes": -119}, True),
        ({"minutes": -120}, False),
        ({"type": "water"}, False),
    ],
)
def test_grouping_rules(report, other, same_incident):
    first = attach_report(report())
    second = attach_report(report(**other))

    assert (first == second) is same_incident


@pytest.mark.parametrize(
    ("status", "same_incident"),
    [("confirmed", True), ("in_progress", True), ("resolved", False), ("rejected", False)],
)
def test_only_active_incidents_receive_reports(report, status, same_incident):
    first = attach_report(report())
    Incident.objects.filter(pk=first.pk).update(status=status)

    assert (attach_report(report()) == first) is same_incident


def test_joins_nearest_incident(report):
    attach_report(report(meters=0))
    near = attach_report(report(meters=800))

    assert attach_report(report(meters=450)) == near


def test_center_and_start_follow_reports(report, now):
    attach_report(report(meters=0))
    incident = attach_report(report(meters=400, minutes=-30))

    incident.refresh_from_db()
    assert incident.reports_count == 2
    assert incident.center.y == pytest.approx(LAT + 200 * METER)
    assert incident.started_at == now - timedelta(minutes=30)


def test_confirmed_at_three_people(report):
    attach_report(report())
    assert attach_report(report()).status == "reported"
    incident = attach_report(report())

    incident.refresh_from_db()
    assert incident.status == "confirmed"
    event = IncidentEvent.objects.get(incident=incident)
    assert (event.from_status, event.to_status, event.actor) == ("reported", "confirmed", None)


def test_same_person_counts_once(report):
    first = report()
    for item in [first, report(user=first.user), report(user=first.user)]:
        incident = attach_report(item)

    assert (incident.reports_count, incident.status) == (3, "reported")


def test_me_too_counts_towards_confirmation(report):
    incident = attach_report(report())
    voter = User.objects.create_user(phone="33000001", full_name="Voisin")
    Confirmation.objects.create(incident=incident, user=voter, kind="still_out")

    assert attach_report(report()).status == "confirmed"


def test_severity_grows_with_people(report):
    severities = [attach_report(report()).severity for _ in range(10)]

    assert severities == ["low"] * 4 + ["medium"] * 5 + ["high"]


@pytest.mark.parametrize(("cancelled", "linked"), [(False, True), (True, False)])
def test_links_scheduled_outage(report, neighborhood, now, cancelled, linked):
    item = report()
    outage = ScheduledOutage.objects.create(
        operator="somelec",
        type="power",
        title="Travaux",
        start_at=now - timedelta(hours=1),
        end_at=now + timedelta(hours=1),
        created_by=item.user,
        is_cancelled=cancelled,
    )
    outage.neighborhoods.add(neighborhood)

    assert attach_report(item).scheduled_outage == (outage if linked else None)


def test_broadcasts_created_then_updated(report, monkeypatch, django_capture_on_commit_callbacks):
    sent = []
    monkeypatch.setattr(grouping, "broadcast", lambda event, data: sent.append((event, data["reports_count"])))

    with django_capture_on_commit_callbacks(execute=True):
        attach_report(report())
        attach_report(report())

    assert sent == [("incident.created", 1), ("incident.updated", 2)]


def test_route_returns_incident(neighborhood, now):
    citizen = User.objects.create_user(phone="22000001", full_name="Citoyen")
    client = APIClient()
    client.force_authenticate(user=citizen)
    payload = {
        "client_id": str(uuid4()),
        "type": "power",
        "lat": LAT,
        "lng": LNG,
        "reported_at": now.isoformat(),
    }

    created = client.post("/api/v1/reports/", payload, format="json")
    again = client.post("/api/v1/reports/", payload, format="json")

    incident = Incident.objects.get()
    assert (created.status_code, again.status_code) == (201, 200)
    assert created.json()["report"]["status"] == "attached"
    assert created.json()["incident"] == {"id": incident.pk, "status": "reported", "reports_count": 1}
    assert again.json() == created.json()


@pytest.mark.django_db(transaction=True)
def test_simultaneous_reports_share_one_incident(report, monkeypatch):
    monkeypatch.setattr(grouping, "broadcast", lambda event, data: None)
    reports = [report() for _ in range(6)]

    def attach(item):
        try:
            attach_report(item)
        finally:
            connection.close()

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(attach, reports))

    assert Incident.objects.get().reports_count == 6
