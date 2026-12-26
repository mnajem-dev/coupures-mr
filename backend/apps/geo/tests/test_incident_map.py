"""Tests de la route 19 : carte des incidents en GeoJSON."""

from datetime import UTC, datetime

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from rest_framework.test import APIClient

from apps.geo.models import Neighborhood
from apps.incidents.models import Incident

pytestmark = pytest.mark.django_db

URL = "/api/v1/incidents/map/"


@pytest.fixture
def neighborhood():
    return Neighborhood.objects.create(
        name_fr="Ksar",
        name_ar="القصر",
        moughataa="Ksar",
        area=MultiPolygon(Polygon.from_bbox((-16.1, 18.0, -15.8, 18.2)), srid=4326),
        center=Point(-15.95, 18.1, srid=4326),
    )


@pytest.fixture
def make(neighborhood):
    def _make(lng=-15.979, lat=18.1015, **fields):
        defaults = {"type": "power", "status": "confirmed", "started_at": datetime(2026, 12, 24, 20, 1, tzinfo=UTC)}
        return Incident.objects.create(
            neighborhood=neighborhood, center=Point(lng, lat, srid=4326), **{**defaults, **fields}
        )

    return _make


def get(**params):
    return APIClient().get(URL, params)


def ids(response):
    assert response.status_code == 200
    return {feature["properties"]["id"] for feature in response.json()["features"]}


def test_public_geojson_has_exactly_the_contract_format(make):
    incident = make(severity="medium", reports_count=4)
    response = get()
    assert response.status_code == 200
    assert response.json() == {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [-15.979, 18.1015]},
                "properties": {
                    "id": incident.id,
                    "type": "power",
                    "status": "confirmed",
                    "severity": "medium",
                    "reports_count": 4,
                    "started_at": "2026-12-24T20:01:00Z",
                },
            }
        ],
    }


def test_empty_map_is_still_a_feature_collection():
    assert get().json() == {"type": "FeatureCollection", "features": []}


def test_only_active_incidents_are_shown(make):
    incidents = {status: make(status=status).id for status in Incident.Status.values}
    assert ids(get()) == {incidents["reported"], incidents["confirmed"], incidents["in_progress"]}


def test_filter_by_type(make):
    power, water = make(type="power"), make(type="water")
    assert ids(get(type="water")) == {water.id}
    assert ids(get()) == {power.id, water.id}


def test_filter_by_bbox(make):
    inside, edge = make(-15.95, 18.05), make(-16.0, 18.05)
    make(-15.85, 18.05)
    make(-15.95, 18.15)
    assert ids(get(bbox="-16.0,18.0,-15.9,18.1")) == {inside.id, edge.id}
    # Les deux coins peuvent arriver dans l'autre sens.
    assert ids(get(bbox="-15.9,18.1,-16.0,18.0")) == {inside.id, edge.id}


def test_filters_combine(make):
    make(-15.95, 18.05, type="power")
    water = make(-15.95, 18.05, type="water")
    make(-15.85, 18.05, type="water")
    assert ids(get(bbox="-16.0,18.0,-15.9,18.1", type="water")) == {water.id}


def test_all_incidents_come_in_one_query_without_pagination(make, django_assert_num_queries):
    expected = {make().id for _ in range(25)}
    with django_assert_num_queries(1):
        response = get()
    assert ids(response) == expected


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("bbox", "1,2,3"),
        ("bbox", "1,2,3,4,5"),
        ("bbox", "a,b,c,d"),
        ("bbox", "-16,18,-15,nan"),
        ("bbox", "-16,18,-15,inf"),
        ("bbox", "-200,18,-15,19"),
        ("bbox", "-16,18,-15,95"),
        ("type", "gas"),
    ],
)
def test_bad_filters_are_rejected(field, value):
    response = get(**{field: value})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert field in response.json()["error"]["fields"]
