"""Statistiques et export CSV : routes 39 à 42."""

import csv
from datetime import UTC, datetime, timedelta
from io import StringIO

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geo.models import Neighborhood
from apps.incidents.models import Incident

pytestmark = pytest.mark.django_db

URL = "/api/v1/stats/"
DECEMBER = {"from": "2026-12-01", "to": "2026-12-31"}


def make_neighborhood(name_fr, name_ar):
    return Neighborhood.objects.create(
        name_fr=name_fr,
        name_ar=name_ar,
        moughataa=name_fr,
        city="Nouakchott",
        area=MultiPolygon(Polygon.from_bbox((-16.0, 18.0, -15.9, 18.1)), srid=4326),
        center=Point(-15.95, 18.05, srid=4326),
    )


@pytest.fixture
def ksar():
    return make_neighborhood("Ksar", "لكصر")


@pytest.fixture
def arafat():
    return make_neighborhood("Arafat", "عرفات")


def add(neighborhood, day=10, hour=8, minutes=60, type="power", status="resolved", start=None):
    start = start or datetime(2026, 12, day, hour, tzinfo=UTC)
    return Incident.objects.create(
        type=type,
        neighborhood=neighborhood,
        center=neighborhood.center,
        status=status,
        reports_count=3,
        started_at=start,
        resolved_at=start + timedelta(minutes=minutes) if status == "resolved" else None,
    )


def get(path, **params):
    return APIClient().get(f"{URL}{path}/", params)


def test_overview(ksar):
    add(ksar, minutes=60)
    add(ksar, minutes=90)
    add(ksar, type="water", minutes=20)

    assert get("overview", **DECEMBER).json() == {
        **DECEMBER,
        "power": {"incidents": 2, "outage_hours": 2.5, "average_duration_minutes": 75},
        "water": {"incidents": 1, "outage_hours": 0.3, "average_duration_minutes": 20},
    }


def test_overview_without_incident():
    empty = {"incidents": 0, "outage_hours": 0.0, "average_duration_minutes": None}

    assert get("overview", **DECEMBER).json() == {**DECEMBER, "power": empty, "water": empty}


def test_ongoing_outage_counts_until_now(ksar):
    add(ksar, status="in_progress", start=timezone.now() - timedelta(hours=3))

    assert get("overview").json()["power"] == {
        "incidents": 1,
        "outage_hours": 3.0,
        "average_duration_minutes": None,
    }


def test_unconfirmed_and_rejected_are_ignored(ksar):
    add(ksar, status="reported")
    add(ksar, status="rejected")

    assert get("overview", **DECEMBER).json()["power"]["incidents"] == 0
    assert get("neighborhoods", **DECEMBER).json() == []
    assert sum(row["incidents"] for row in get("hours").json()) == 0


def test_period_includes_both_days(ksar):
    for start in ["2026-12-09T23:59", "2026-12-10T00:00", "2026-12-11T23:59", "2026-12-12T00:00"]:
        add(ksar, start=datetime.fromisoformat(f"{start}+00:00"))

    period = {"from": "2026-12-10", "to": "2026-12-11"}
    assert get("overview", **period).json()["power"]["incidents"] == 2


def test_default_period_is_the_last_30_days(ksar):
    today = timezone.localdate()
    add(ksar, start=timezone.now() - timedelta(days=29))
    add(ksar, start=timezone.now() - timedelta(days=30))

    data = get("overview").json()

    assert (data["from"], data["to"]) == (str(today - timedelta(days=29)), str(today))
    assert data["power"]["incidents"] == 1


def test_neighborhoods_ranked_by_hours(ksar, arafat):
    for _ in range(3):
        add(ksar, minutes=10)
    add(arafat, minutes=120)
    add(arafat, minutes=30, type="water")

    rows = get("neighborhoods", **DECEMBER).json()
    assert rows == [
        {"neighborhood": {"id": arafat.pk, "name": "Arafat"}, "incidents": 2, "outage_hours": 2.5},
        {"neighborhood": {"id": ksar.pk, "name": "Ksar"}, "incidents": 3, "outage_hours": 0.5},
    ]
    [row] = get("neighborhoods", **DECEMBER, type="water").json()
    assert (row["neighborhood"]["name"], row["outage_hours"]) == ("Arafat", 0.5)


def test_neighborhood_name_in_arabic(ksar):
    add(ksar)
    response = APIClient().get(f"{URL}neighborhoods/", DECEMBER, headers={"Accept-Language": "ar"})

    assert response.json()[0]["neighborhood"]["name"] == "لكصر"


def test_hours_always_24_rows(ksar):
    add(ksar, hour=0)
    add(ksar, hour=23)
    add(ksar, hour=23, type="water")

    rows = get("hours").json()
    assert [row["hour"] for row in rows] == list(range(24))
    assert {row["hour"]: row["incidents"] for row in rows if row["incidents"]} == {0: 1, 23: 2}
    assert get("hours", type="water").json()[23]["incidents"] == 1


@pytest.mark.parametrize(
    ("path", "params", "field"),
    [
        ("overview", {"from": "2026-12-31", "to": "2026-12-01"}, "from"),
        ("overview", {"from": "31/12/2026"}, "from"),
        ("overview", {"to": "0001-01-01"}, "to"),
        ("neighborhoods", {"type": "gas"}, "type"),
        ("hours", {"type": "gas"}, "type"),
    ],
)
def test_invalid_filters(path, params, field):
    response = get(path, **params)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert field in response.json()["error"]["fields"]


def client_for(role):
    client = APIClient()
    client.force_authenticate(User.objects.create_user(phone="22000001", full_name="Test", role=role))
    return client


def test_export_csv(ksar):
    done = add(ksar, minutes=90)
    rejected = add(ksar, day=11, status="rejected")
    add(ksar, start=datetime(2026, 11, 30, tzinfo=UTC))

    response = client_for("agent").get(f"{URL}export.csv/", DECEMBER, headers={"Accept": "text/csv"})

    assert response.status_code == 200
    assert response["Content-Type"] == "text/csv; charset=utf-8"
    assert response["Content-Disposition"] == 'attachment; filename="incidents_2026-12-01_2026-12-31.csv"'
    text = response.content.decode()
    assert text.startswith("\ufeffid;type;")
    first, second = csv.DictReader(StringIO(text.removeprefix("\ufeff")), delimiter=";")
    assert first == {
        "id": str(done.pk),
        "type": "power",
        "status": "resolved",
        "severity": "low",
        "neighborhood": "Ksar",
        "reports_count": "3",
        "started_at": "2026-12-10 08:00",
        "resolved_at": "2026-12-10 09:30",
        "duration_minutes": "90",
    }
    assert (second["id"], second["status"], second["duration_minutes"]) == (str(rejected.pk), "rejected", "")


@pytest.mark.parametrize(("role", "status"), [("citizen", 403), ("agent", 200), ("moderator", 200), ("admin", 200)])
def test_export_roles(role, status):
    assert client_for(role).get(f"{URL}export.csv/").status_code == status


def test_export_errors():
    assert APIClient().get(f"{URL}export.csv/").status_code == 401
    response = client_for("agent").get(f"{URL}export.csv/", {"from": "hier"})
    assert response.json()["error"]["code"] == "validation_error"
