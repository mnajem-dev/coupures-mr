"""Tests de la commande load_neighborhoods."""

import json
from itertools import combinations

import pytest
from django.contrib.gis.geos import Point
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.geo.models import Neighborhood

pytestmark = pytest.mark.django_db

SQUARE = [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]
# Forme en U : son centre de gravité tombe dans le creux, hors du contour.
U_SHAPE = [[[0, 0], [9, 0], [9, 9], [8, 9], [8, 1], [1, 1], [1, 9], [0, 9], [0, 0]]]
BOW_TIE = [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]


def write(tmp_path, *features):
    path = tmp_path / "quartiers.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
    return path


def feature(coordinates, name="Test", **extra):
    properties = {"name_fr": name, "name_ar": "اختبار", "moughataa": name, **extra}
    return {"type": "Feature", "properties": properties, "geometry": {"type": "Polygon", "coordinates": coordinates}}


def test_loads_the_nine_moughataas():
    call_command("load_neighborhoods")
    assert set(Neighborhood.objects.values_list("name_fr", flat=True)) == {
        "Arafat",
        "Dar Naim",
        "El Mina",
        "Ksar",
        "Riyadh",
        "Sebkha",
        "Tevragh Zeina",
        "Teyarett",
        "Toujounine",
    }
    for neighborhood in Neighborhood.objects.all():
        assert neighborhood.name_ar
        assert neighborhood.area.valid
        assert neighborhood.area.contains(neighborhood.center)


def test_neighborhoods_do_not_overlap():
    # Un signalement doit tomber dans un seul quartier.
    call_command("load_neighborhoods")
    for first, second in combinations(Neighborhood.objects.all(), 2):
        assert first.area.intersection(second.area).area < 1e-9, f"{first} / {second}"


@pytest.mark.parametrize(
    ("lng", "lat", "expected"),
    [
        (-15.9099, 18.0724, "Toujounine"),
        (-15.9553, 18.0107, "Riyadh"),
        (-15.9771, 18.0650, "El Mina"),
        (-16.0026, 18.0712, "Sebkha"),
        (-15.9944, 18.1089, "Tevragh Zeina"),  # Las Palmas
    ],
)
def test_known_places_are_in_the_right_neighborhood(lng, lat, expected):
    call_command("load_neighborhoods")
    found = Neighborhood.objects.filter(area__contains=Point(lng, lat, srid=4326))
    assert [n.name_fr for n in found] == [expected]


def test_can_be_run_twice_and_keeps_ids():
    call_command("load_neighborhoods")
    ids = dict(Neighborhood.objects.values_list("name_fr", "id"))
    call_command("load_neighborhoods")
    assert dict(Neighborhood.objects.values_list("name_fr", "id")) == ids


def test_center_stays_inside_a_concave_area(tmp_path):
    call_command("load_neighborhoods", file=write(tmp_path, feature(U_SHAPE)))
    neighborhood = Neighborhood.objects.get()
    assert not neighborhood.area.contains(neighborhood.area.centroid)
    assert neighborhood.area.contains(neighborhood.center)


def test_an_error_loads_nothing(tmp_path):
    path = write(tmp_path, feature(SQUARE, "Bon"), feature(BOW_TIE, "Mauvais"))
    with pytest.raises(CommandError, match="n°2"):
        call_command("load_neighborhoods", file=path)
    assert not Neighborhood.objects.exists()


def test_missing_field_and_missing_file(tmp_path):
    broken = feature(SQUARE)
    del broken["properties"]["name_ar"]
    with pytest.raises(CommandError, match="name_ar"):
        call_command("load_neighborhoods", file=write(tmp_path, broken))
    with pytest.raises(CommandError, match="Impossible de lire"):
        call_command("load_neighborhoods", file=tmp_path / "absent.geojson")
