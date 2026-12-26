"""Tests des routes 14, 15 et 16."""

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from rest_framework.test import APIClient

from apps.geo.models import Neighborhood

pytestmark = pytest.mark.django_db

URL = "/api/v1/neighborhoods/"


def make(name_fr, name_ar, west, city="Nouakchott"):
    """Quartier carré de 0,1 degré de côté, dont le bord ouest est à la longitude donnée."""
    return Neighborhood.objects.create(
        name_fr=name_fr,
        name_ar=name_ar,
        moughataa=name_fr,
        city=city,
        area=MultiPolygon(Polygon.from_bbox((west, 18.0, west + 0.1, 18.1)), srid=4326),
        center=Point(west + 0.05, 18.05, srid=4326),
    )


@pytest.fixture
def ksar():
    return make("Ksar", "القصر", -16.0)


@pytest.fixture
def arafat():
    return make("Arafat", "عرفات", -15.9)


@pytest.fixture
def client():
    return APIClient()


def assert_error(response, status, code):
    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_list_is_a_plain_public_array_in_the_contract_format(client, ksar, arafat):
    response = client.get(URL)
    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["Arafat", "Ksar"]
    assert response.json()[1] == {
        "id": ksar.id,
        "name": "Ksar",
        "moughataa": "Ksar",
        "city": "Nouakchott",
        "center": {"lat": pytest.approx(18.05), "lng": pytest.approx(-15.95)},
    }


def test_list_can_be_filtered_by_city(client, ksar):
    make("Nouadhibou centre", "نواذيبو", -17.0, city="Nouadhibou")
    response = client.get(URL, {"city": "nouadhibou"})
    assert [item["name"] for item in response.json()] == ["Nouadhibou centre"]
    assert client.get(URL, {"city": "Rosso"}).json() == []


def test_list_runs_one_query(client, ksar, arafat, django_assert_num_queries):
    with django_assert_num_queries(1):
        client.get(URL)


@pytest.mark.parametrize(("language", "name"), [("ar", "القصر"), ("ar-MR,ar;q=0.9", "القصر"), ("fr", "Ksar")])
def test_name_follows_accept_language(client, ksar, language, name):
    headers = {"Accept-Language": language}
    assert client.get(URL, headers=headers).json()[0]["name"] == name
    assert client.get(f"{URL}{ksar.id}/", headers=headers).json()["name"] == name
    assert client.get(f"{URL}locate/?lat=18.05&lng=-15.95", headers=headers).json()["name"] == name


def test_detail_gives_the_area_only_when_asked(client, ksar):
    without_area = client.get(f"{URL}{ksar.id}/").json()
    assert "area" not in without_area
    assert "area" not in client.get(f"{URL}{ksar.id}/?with_area=false").json()

    with_area = client.get(f"{URL}{ksar.id}/?with_area=true").json()
    area = with_area.pop("area")
    assert with_area == without_area
    assert area["type"] == "MultiPolygon"
    # GeoJSON : longitude d'abord, puis latitude.
    assert area["coordinates"][0][0][0] == pytest.approx([-16.0, 18.0])


def test_detail_errors(client, ksar):
    assert_error(client.get(f"{URL}{ksar.id + 1}/"), 404, "not_found")
    assert_error(client.get(f"{URL}{ksar.id}/?with_area=peut-etre"), 400, "validation_error")


def test_locate_finds_the_neighborhood_containing_the_point(client, ksar, arafat):
    assert client.get(f"{URL}locate/?lat=18.05&lng=-15.95").json()["id"] == ksar.id
    assert client.get(f"{URL}locate/?lat=18.05&lng=-15.85").json()["id"] == arafat.id


def test_locate_on_a_shared_border_gives_one_neighborhood(client, ksar, arafat):
    response = client.get(f"{URL}locate/?lat=18.05&lng=-15.9")
    assert response.status_code == 200
    assert response.json()["id"] == ksar.id


def test_locate_outside_every_neighborhood(client, ksar):
    assert_error(client.get(f"{URL}locate/?lat=10&lng=10"), 404, "not_found")


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ("lat=18", "lng"),
        ("lng=-15", "lat"),
        ("lat=abc&lng=-15", "lat"),
        ("lat=95&lng=-15", "lat"),
        ("lat=18&lng=nan", "lng"),
    ],
)
def test_locate_rejects_bad_coordinates(client, query, field):
    response = client.get(f"{URL}locate/?{query}")
    assert_error(response, 400, "validation_error")
    assert field in response.json()["error"]["fields"]
