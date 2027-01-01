"""Routes 6 à 11 du contrat : téléphones et abonnements aux quartiers."""

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from rest_framework.test import APIClient

from apps.accounts.models import Device, Subscription, User
from apps.geo.models import Neighborhood

DEVICES = "/api/v1/devices/"
SUBSCRIPTIONS = "/api/v1/subscriptions/"
TOKEN = "ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]"


def make_user(phone, **extra):
    return User.objects.create_user(phone=phone, full_name="Test", **extra)


def client_for(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def user(db):
    return make_user("36000001")


@pytest.fixture
def other(db):
    return make_user("36000002")


@pytest.fixture
def client(user):
    return client_for(user)


@pytest.fixture
def places(db):
    return [
        Neighborhood.objects.create(
            name_fr=name_fr,
            name_ar=name_ar,
            moughataa=name_fr,
            area=MultiPolygon(Polygon.from_bbox((-16.0, 18.0, -15.9, 18.1)), srid=4326),
            center=Point(-15.95, 18.05, srid=4326),
        )
        for name_fr, name_ar in (("Ksar", "لكصر"), ("Tevragh Zeina", "تفرغ زينة"))
    ]


def assert_error(response, http_status, code, *fields):
    assert response.status_code == http_status, response.data
    assert response.data["error"]["code"] == code
    assert set(response.data["error"]["fields"]) == set(fields)


# Route 6
def test_register_a_device(client, user):
    response = client.post(DEVICES, {"expo_token": TOKEN, "platform": "android"}, format="json")
    assert response.status_code == 201
    device = Device.objects.get()
    assert device.user == user
    assert response.json() == {"id": device.pk, "expo_token": TOKEN, "platform": "android"}


def test_a_known_device_answers_200(client):
    payload = {"expo_token": TOKEN, "platform": "android"}
    first = client.post(DEVICES, payload, format="json")
    second = client.post(DEVICES, payload, format="json")
    assert second.status_code == 200
    assert second.json() == first.json()
    assert Device.objects.count() == 1


def test_a_shared_phone_follows_the_connected_account(client, user, other):
    device = Device.objects.create(user=other, expo_token=TOKEN, platform="android")
    response = client.post(DEVICES, {"expo_token": TOKEN, "platform": "android"}, format="json")
    assert response.status_code == 200
    device.refresh_from_db()
    assert device.user == user


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("expo_token", "n-importe-quoi"),
        ("expo_token", "ExponentPushToken[]"),
        ("expo_token", f"ExponentPushToken[{'x' * 255}]"),
        ("platform", "windows"),
    ],
)
def test_register_an_invalid_device(client, field, value):
    payload = {"expo_token": TOKEN, "platform": "android", field: value}
    assert_error(client.post(DEVICES, payload, format="json"), 400, "validation_error", field)
    assert not Device.objects.exists()


# Route 7
def test_delete_my_device_only(client, user, other):
    mine = Device.objects.create(user=user, expo_token=TOKEN, platform="ios")
    theirs = Device.objects.create(user=other, expo_token="ExpoPushToken[y]", platform="ios")
    assert client.delete(f"{DEVICES}{mine.pk}/").status_code == 204
    assert_error(client.delete(f"{DEVICES}{mine.pk}/"), 404, "not_found")
    assert_error(client.delete(f"{DEVICES}{theirs.pk}/"), 404, "not_found")
    assert list(Device.objects.all()) == [theirs]


# Route 8
def test_list_my_subscriptions(client, user, other, places, django_assert_num_queries):
    mine = [Subscription.objects.create(user=user, neighborhood=place) for place in places]
    Subscription.objects.create(user=other, neighborhood=places[0])
    with django_assert_num_queries(1):
        response = client.get(SUBSCRIPTIONS)
    assert response.status_code == 200
    assert response.json() == [
        {
            "id": subscription.pk,
            "neighborhood": {"id": subscription.neighborhood_id, "name": subscription.neighborhood.name_fr},
            "types": "both",
            "notify_end": True,
        }
        for subscription in mine
    ]


def test_neighborhood_name_follows_accept_language(client, user, places):
    Subscription.objects.create(user=user, neighborhood=places[0])
    response = client.get(SUBSCRIPTIONS, HTTP_ACCEPT_LANGUAGE="ar")
    assert response.json()[0]["neighborhood"]["name"] == "لكصر"


# Route 9
@pytest.mark.parametrize("role", User.Role.values)
def test_every_role_can_subscribe(places, role):
    user = make_user("36000009", role=role)
    payload = {"neighborhood_id": places[0].pk, "types": "water", "notify_end": False}
    response = client_for(user).post(SUBSCRIPTIONS, payload, format="json")
    assert response.status_code == 201
    subscription = Subscription.objects.get(user=user)
    assert response.json() == {
        "id": subscription.pk,
        "neighborhood": {"id": places[0].pk, "name": "Ksar"},
        "types": "water",
        "notify_end": False,
    }


def test_subscribe_uses_the_contract_defaults(client, places):
    response = client.post(SUBSCRIPTIONS, {"neighborhood_id": places[0].pk}, format="json")
    assert response.status_code == 201
    assert (response.json()["types"], response.json()["notify_end"]) == ("both", True)


def test_subscribe_twice_is_a_duplicate(client, other, places):
    payload = {"neighborhood_id": places[0].pk, "types": "water", "notify_end": True}
    # L'abonnement d'un autre utilisateur ne compte pas.
    Subscription.objects.create(user=other, neighborhood=places[0])
    assert client.post(SUBSCRIPTIONS, payload, format="json").status_code == 201
    assert_error(client.post(SUBSCRIPTIONS, {**payload, "types": "power"}, format="json"), 409, "duplicate")
    assert Subscription.objects.get(user__phone="+22236000001").types == "water"


@pytest.mark.parametrize(
    ("field", "value"), [("neighborhood_id", 999999), ("neighborhood_id", None), ("types", "gas"), ("notify_end", "?")]
)
def test_subscribe_names_the_invalid_field(client, places, field, value):
    payload = {"neighborhood_id": places[0].pk, "types": "both", "notify_end": True, field: value}
    assert_error(client.post(SUBSCRIPTIONS, payload, format="json"), 400, "validation_error", field)


# Route 10
def test_update_a_subscription(client, user, places):
    subscription = Subscription.objects.create(user=user, neighborhood=places[0])
    url = f"{SUBSCRIPTIONS}{subscription.pk}/"
    response = client.patch(url, {"types": "power", "neighborhood_id": places[1].pk}, format="json")
    assert response.status_code == 200
    # Le quartier ne change pas : il faut un autre abonnement.
    assert response.json() == {
        "id": subscription.pk,
        "neighborhood": {"id": places[0].pk, "name": "Ksar"},
        "types": "power",
        "notify_end": True,
    }
    assert client.patch(url, {"notify_end": False}, format="json").json()["types"] == "power"
    assert_error(client.patch(url, {"types": "gas"}, format="json"), 400, "validation_error", "types")


# Route 11
def test_delete_a_subscription(client, user, places):
    subscription = Subscription.objects.create(user=user, neighborhood=places[0])
    assert client.delete(f"{SUBSCRIPTIONS}{subscription.pk}/").status_code == 204
    assert not Subscription.objects.exists()


def test_the_subscription_of_someone_else_is_not_found(client, other, places):
    subscription = Subscription.objects.create(user=other, neighborhood=places[0])
    url = f"{SUBSCRIPTIONS}{subscription.pk}/"
    assert_error(client.patch(url, {"types": "water"}, format="json"), 404, "not_found")
    assert_error(client.delete(url), 404, "not_found")
    subscription.refresh_from_db()
    assert subscription.types == "both"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("post", DEVICES),
        ("delete", f"{DEVICES}1/"),
        ("get", SUBSCRIPTIONS),
        ("post", SUBSCRIPTIONS),
        ("patch", f"{SUBSCRIPTIONS}1/"),
        ("delete", f"{SUBSCRIPTIONS}1/"),
    ],
)
def test_every_route_needs_an_active_account(method, url):
    assert_error(getattr(APIClient(), method)(url), 401, "not_authenticated")
    blocked = client_for(make_user("36000003", is_blocked=True))
    assert_error(getattr(blocked, method)(url), 403, "account_blocked")
