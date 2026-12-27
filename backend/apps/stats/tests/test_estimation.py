"""Estimation de la fin d'une coupure : route 43."""

from datetime import timedelta

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geo.models import Neighborhood
from apps.incidents.models import Incident, ScheduledOutage

pytestmark = pytest.mark.django_db


def make_neighborhood(name):
    return Neighborhood.objects.create(
        name_fr=name,
        name_ar=name,
        moughataa=name,
        city="Nouakchott",
        area=MultiPolygon(Polygon.from_bbox((-16.0, 18.0, -15.9, 18.1)), srid=4326),
        center=Point(-15.95, 18.05, srid=4326),
    )


@pytest.fixture
def ksar():
    return make_neighborhood("Ksar")


@pytest.fixture
def arafat():
    return make_neighborhood("Arafat")


def add(neighborhood, started_at, status="confirmed", type="power", **fields):
    return Incident.objects.create(
        type=type, neighborhood=neighborhood, center=neighborhood.center, status=status, started_at=started_at, **fields
    )


def add_past(neighborhood, *minutes, type="power", status="resolved"):
    start = timezone.now() - timedelta(days=5)
    for duration in minutes:
        add(neighborhood, start, status, type, resolved_at=start + timedelta(minutes=duration))


def ongoing(neighborhood, minutes=0, **fields):
    return add(neighborhood, timezone.now() - timedelta(minutes=minutes), **fields)


def get(incident_id):
    return APIClient().get(f"/api/v1/incidents/{incident_id}/estimate/")


def estimated(incident):
    """(durée totale estimée en minutes, confiance)"""
    data = get(incident.pk).json()
    end = data["estimated_end_at"] and parse_datetime(data["estimated_end_at"])
    return end and round((end - incident.started_at) / timedelta(minutes=1)), data["confidence"]


def test_response_format(ksar):
    add_past(ksar, 120)
    incident = ongoing(ksar)

    response = get(incident.pk)

    assert response.status_code == 200
    assert set(response.json()) == {"incident_id", "estimated_end_at", "confidence"}
    assert response.json()["incident_id"] == incident.pk


def test_median_ignores_extreme_durations(ksar):
    add_past(ksar, 60, 120, 900)

    assert estimated(ongoing(ksar))[0] == 120


def test_only_longer_outages_are_compared(ksar):
    add_past(ksar, 30, 40, 50, 200, 240, 280)

    assert estimated(ongoing(ksar, minutes=100))[0] == 240


def test_other_type_and_rejected_incidents_are_ignored(ksar):
    add_past(ksar, 100)
    add_past(ksar, 500, 500, type="water")
    add_past(ksar, 500, 500, status="rejected")

    assert estimated(ongoing(ksar))[0] == 100


def test_neighborhood_history_is_preferred(ksar, arafat):
    add_past(ksar, *[60] * 8)
    add_past(arafat, *[300] * 20)

    assert estimated(ongoing(ksar))[0] == 60


def test_city_history_when_neighborhood_has_too_little(ksar, arafat):
    add_past(ksar, *[60] * 7)
    add_past(arafat, *[300] * 20)

    assert estimated(ongoing(ksar))[0] == 300


@pytest.mark.parametrize(
    ("durations", "expected"),
    [
        ([100], "low"),
        ([100] * 7, "low"),
        ([100] * 8, "medium"),
        ([100] * 19, "medium"),
        ([100] * 20, "high"),
        ([70, 100, 130] * 8, "medium"),  # nombreuses, mais assez différentes
        ([20, 100, 400] * 8, "low"),  # nombreuses, mais trop différentes
    ],
)
def test_confidence(ksar, durations, expected):
    add_past(ksar, *durations)

    assert estimated(ongoing(ksar))[1] == expected


def test_no_comparable_outage(ksar):
    add_past(ksar, 60, 90)

    assert estimated(ongoing(ksar, minutes=600)) == (None, "low")


@pytest.mark.parametrize(
    ("end_in", "is_cancelled", "expected"),
    [(90, False, (150, "high")), (90, True, (200, "low")), (-10, False, (200, "low"))],
)
def test_scheduled_outage(ksar, end_in, is_cancelled, expected):
    """La fin prévue par l'opérateur est suivie, sauf si la coupure est annulée ou dépasse l'heure prévue."""
    add_past(ksar, 200)
    now = timezone.now()
    outage = ScheduledOutage.objects.create(
        operator="somelec",
        type="power",
        title="Travaux",
        start_at=now - timedelta(hours=1),
        end_at=now + timedelta(minutes=end_in),
        is_cancelled=is_cancelled,
        created_by=User.objects.create_user(phone="+22220000001", password="motdepasse", full_name="Agent"),
    )

    assert estimated(ongoing(ksar, minutes=60, scheduled_outage=outage)) == expected


def test_resolved_incident_gives_its_real_end(ksar):
    add_past(ksar, 75)

    assert estimated(Incident.objects.get()) == (75, "high")


def test_rejected_incident_has_no_estimate(ksar):
    add_past(ksar, 100)

    assert estimated(ongoing(ksar, status="rejected")) == (None, "low")


def test_unknown_incident():
    response = get(999)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
