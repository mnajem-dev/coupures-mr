from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geo.models import Neighborhood
from apps.incidents.models import ScheduledOutage

pytestmark = pytest.mark.django_db

URL = "/api/v1/scheduled-outages/"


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
def agent():
    return User.objects.create_user(
        phone="26000001",
        full_name="Agent SOMELEC",
        role=User.Role.AGENT,
        operator=User.Operator.SOMELEC,
    )


@pytest.fixture
def other_agent():
    return User.objects.create_user(
        phone="26000002",
        full_name="Deuxième agent",
        role=User.Role.AGENT,
        operator=User.Operator.SOMELEC,
    )


@pytest.fixture
def admin():
    return User.objects.create_user(
        phone="26000003",
        full_name="Administrateur Test",
        role=User.Role.ADMIN,
    )


@pytest.fixture
def citizen():
    return User.objects.create_user(
        phone="26000004",
        full_name="Citoyen Test",
        role=User.Role.CITIZEN,
    )


@pytest.fixture
def moderator():
    return User.objects.create_user(
        phone="26000005",
        full_name="Modérateur Test",
        role=User.Role.MODERATOR,
    )


@pytest.fixture
def outage(neighborhood, agent):
    start = timezone.now() + timedelta(days=1)

    instance = ScheduledOutage.objects.create(
        operator="somelec",
        type="power",
        title="Travaux électriques",
        description="Maintenance du réseau.",
        start_at=start,
        end_at=start + timedelta(hours=3),
        created_by=agent,
    )

    instance.neighborhoods.add(neighborhood)

    return instance


@pytest.fixture
def payload(neighborhood):
    start = timezone.now() + timedelta(days=2)

    return {
        "type": "power",
        "title": "Maintenance électrique",
        "description": "Remplacement du transformateur.",
        "neighborhood_ids": [neighborhood.pk],
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=4)).isoformat(),
    }


@pytest.fixture
def notification_mock():
    with patch("apps.incidents.scheduled_views.notify_scheduled_outage") as mock:
        yield mock


def authenticated_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def detail_url(outage):
    return f"{URL}{outage.pk}/"


def cancel_url(outage):
    return f"{URL}{outage.pk}/cancel/"


# ROUTE 28 - LISTE DES COUPURES


# Test 1 - Liste publique
def test_public_list(outage):
    response = APIClient().get(URL)

    assert response.status_code == 200
    assert set(response.data) == {"count", "next", "previous", "results"}
    assert response.data["count"] == 1
    assert response.data["next"] is None
    assert response.data["previous"] is None
    assert response.data["results"][0]["id"] == outage.pk


# Test 2 - Liste vide
def test_empty_list():
    response = APIClient().get(URL)

    assert response.status_code == 200
    assert response.data == {"count": 0, "next": None, "previous": None, "results": []}


# Test 3 - Filtre par type
def test_filter_by_type(outage):
    response = APIClient().get(URL, {"type": "power"})

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert len(response.data["results"]) == 1


# Test 4 - Filtre sans résultat
def test_filter_wrong_type(outage):
    response = APIClient().get(URL, {"type": "water"})

    assert response.status_code == 200
    assert response.data == {"count": 0, "next": None, "previous": None, "results": []}


# Test 5 - Filtre par quartier
def test_filter_by_neighborhood(outage, neighborhood):
    response = APIClient().get(
        URL,
        {"neighborhood": neighborhood.pk},
    )

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert len(response.data["results"]) == 1


# Test 6 - Filtre par période
def test_filter_by_date(outage):
    response = APIClient().get(
        URL,
        {
            "from": outage.start_at.date().isoformat(),
            "to": outage.end_at.date().isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert len(response.data["results"]) == 1


# Test 7 - Période incorrecte
def test_invalid_filter_dates():
    response = APIClient().get(
        URL,
        {
            "from": "2027-01-10",
            "to": "2027-01-01",
        },
    )

    assert response.status_code == 400


# Test 8 - Type incorrect
def test_invalid_filter_type():
    response = APIClient().get(URL, {"type": "internet"})

    assert response.status_code == 400


# Pagination : page_size, liens et filtres conservés
def test_list_pages(outage, neighborhood, agent):
    for days in (2, 3):
        start = outage.start_at + timedelta(days=days)
        other = ScheduledOutage.objects.create(
            operator="somelec",
            type="power",
            title=f"Travaux {days}",
            start_at=start,
            end_at=start + timedelta(hours=1),
            created_by=agent,
        )
        other.neighborhoods.add(neighborhood)

    first = APIClient().get(URL, {"type": "power", "page_size": 2})

    assert first.status_code == 200
    assert first.data["count"] == 3
    assert len(first.data["results"]) == 2
    assert first.data["previous"] is None
    assert "type=power" in first.data["next"]

    second = APIClient().get(first.data["next"])

    assert second.status_code == 200
    assert second.data["next"] is None
    assert second.data["previous"] is not None

    ids = [item["id"] for item in first.data["results"] + second.data["results"]]
    assert ids == list(ScheduledOutage.objects.order_by("start_at").values_list("id", flat=True))


# Pagination : page inexistante
def test_list_unknown_page(outage):
    response = APIClient().get(URL, {"page": 2})

    assert response.status_code == 404
    assert response.data["error"]["code"] == "not_found"


# ROUTE 29 - DÉTAIL


# Test 9 - Consultation publique
def test_public_detail(outage):
    response = APIClient().get(detail_url(outage))

    assert response.status_code == 200
    assert response.data["id"] == outage.pk
    assert response.data["operator"] == "somelec"
    assert response.data["type"] == "power"
    assert response.data["is_cancelled"] is False
    assert response.data["created_by_id"] == outage.created_by_id


# Test 10 - Quartier en français
def test_french_neighborhood(outage, neighborhood):
    response = APIClient().get(
        detail_url(outage),
        HTTP_ACCEPT_LANGUAGE="fr",
    )

    assert response.status_code == 200
    assert response.data["neighborhoods"][0]["name"] == neighborhood.name_fr


# Test 11 - Quartier en arabe
def test_arabic_neighborhood(outage, neighborhood):
    response = APIClient().get(
        detail_url(outage),
        HTTP_ACCEPT_LANGUAGE="ar",
    )

    assert response.status_code == 200
    assert response.data["neighborhoods"][0]["name"] == neighborhood.name_ar


# Test 12 - Coupure introuvable
def test_outage_not_found():
    response = APIClient().get(f"{URL}999999/")

    assert response.status_code == 404


# ROUTE 30 - CRÉATION


# Test 13 - Création par un agent
def test_agent_create(agent, payload, notification_mock):
    client = authenticated_client(agent)

    response = client.post(URL, payload, format="json")

    assert response.status_code == 201, response.data

    outage = ScheduledOutage.objects.get()

    assert outage.created_by == agent
    assert outage.operator == "somelec"
    assert outage.neighborhoods.count() == 1
    assert outage.is_cancelled is False

    notification_mock.assert_called_once_with(
        "scheduled_published",
        outage,
    )


# Test 14 - Création par un administrateur
def test_admin_create(admin, payload, notification_mock):
    payload["operator"] = "somelec"

    response = authenticated_client(admin).post(
        URL,
        payload,
        format="json",
    )

    assert response.status_code == 201, response.data
    assert ScheduledOutage.objects.count() == 1


# Test 15 - Administrateur sans opérateur
def test_admin_missing_operator(admin, payload):
    response = authenticated_client(admin).post(
        URL,
        payload,
        format="json",
    )

    assert response.status_code == 400
    assert ScheduledOutage.objects.count() == 0


# Test 16 - Citoyen interdit
def test_citizen_cannot_create(citizen, payload):
    response = authenticated_client(citizen).post(
        URL,
        payload,
        format="json",
    )

    assert response.status_code == 403
    assert ScheduledOutage.objects.count() == 0


# Test 17 - Modérateur interdit
def test_moderator_cannot_create(moderator, payload):
    response = authenticated_client(moderator).post(
        URL,
        payload,
        format="json",
    )

    assert response.status_code == 403


# Test 18 - Utilisateur non connecté
def test_create_without_auth(payload):
    response = APIClient().post(URL, payload, format="json")

    assert response.status_code == 401


# Test 19 - Compte bloqué
def test_blocked_agent(agent, payload):
    agent.is_blocked = True
    agent.save()

    response = authenticated_client(agent).post(
        URL,
        payload,
        format="json",
    )

    assert response.status_code == 403
    assert response.data["error"]["code"] == "account_blocked"


# Test 20 - Type incompatible avec l'opérateur
def test_wrong_operator(agent, payload):
    payload["type"] = "water"

    response = authenticated_client(agent).post(
        URL,
        payload,
        format="json",
    )

    assert response.status_code == 400
    assert ScheduledOutage.objects.count() == 0


# Test 21 - Création SNDE
def test_snde_create(agent, payload, notification_mock):
    agent.operator = User.Operator.SNDE
    agent.save()

    payload["type"] = "water"

    response = authenticated_client(agent).post(
        URL,
        payload,
        format="json",
    )

    assert response.status_code == 201, response.data
    assert response.data["operator"] == "snde"


# Test 22 - Date de fin incorrecte
def test_invalid_dates(agent, payload):
    payload["end_at"] = payload["start_at"]

    response = authenticated_client(agent).post(
        URL,
        payload,
        format="json",
    )

    assert response.status_code == 400
    assert ScheduledOutage.objects.count() == 0


# Test 23 - Aucun quartier
def test_empty_neighborhoods(agent, payload):
    payload["neighborhood_ids"] = []

    response = authenticated_client(agent).post(
        URL,
        payload,
        format="json",
    )

    assert response.status_code == 400


# Test 24 - Quartier inexistant
def test_unknown_neighborhood(agent, payload):
    payload["neighborhood_ids"] = [999999]

    response = authenticated_client(agent).post(
        URL,
        payload,
        format="json",
    )

    assert response.status_code == 400


# Test 25 - Quartier en double
def test_duplicate_neighborhood(agent, payload, neighborhood):
    payload["neighborhood_ids"] = [
        neighborhood.pk,
        neighborhood.pk,
    ]

    response = authenticated_client(agent).post(
        URL,
        payload,
        format="json",
    )

    assert response.status_code == 400


# Test 26 - Titre trop long
def test_long_title(agent, payload):
    payload["title"] = "a" * 151

    response = authenticated_client(agent).post(
        URL,
        payload,
        format="json",
    )

    assert response.status_code == 400


# ROUTE 31 - MODIFICATION


# Test 27 - Modification par l'auteur
def test_owner_update(agent, outage):
    response = authenticated_client(agent).patch(
        detail_url(outage),
        {"title": "Nouveau titre"},
        format="json",
    )

    assert response.status_code == 200, response.data

    outage.refresh_from_db()

    assert outage.title == "Nouveau titre"


# Test 28 - Modification par un autre agent
def test_other_agent_cannot_update(other_agent, outage):
    response = authenticated_client(other_agent).patch(
        detail_url(outage),
        {"title": "Modification interdite"},
        format="json",
    )

    assert response.status_code == 403

    outage.refresh_from_db()

    assert outage.title == "Travaux électriques"


# Test 29 - Modification par un administrateur
def test_admin_update(admin, outage):
    response = authenticated_client(admin).patch(
        detail_url(outage),
        {"description": "Nouvelle description"},
        format="json",
    )

    assert response.status_code == 200, response.data

    outage.refresh_from_db()

    assert outage.description == "Nouvelle description"


# Test 30 - Modification avec une date incorrecte
def test_update_invalid_date(agent, outage):
    response = authenticated_client(agent).patch(
        detail_url(outage),
        {"end_at": (outage.start_at - timedelta(hours=1)).isoformat()},
        format="json",
    )

    assert response.status_code == 400


# Coupure annulée : plus aucune modification, même par un administrateur
@pytest.mark.parametrize("role", ["agent", "admin"])
def test_cancelled_outage_cannot_be_updated(role, request, outage, notification_mock):
    client = authenticated_client(request.getfixturevalue(role))
    assert client.post(cancel_url(outage), {}, format="json").status_code == 200

    response = client.patch(
        detail_url(outage),
        {
            "title": "Nouveau titre",
            "start_at": (outage.start_at + timedelta(days=1)).isoformat(),
            "end_at": (outage.end_at + timedelta(days=1)).isoformat(),
        },
        format="json",
    )

    assert response.status_code == 409
    assert response.data == {
        "error": {
            "code": "invalid_transition",
            "message": "Une coupure annulée ne peut plus être modifiée.",
            "fields": {},
        }
    }

    start_at = outage.start_at
    outage.refresh_from_db()

    assert outage.title == "Travaux électriques"
    assert outage.start_at == start_at
    assert outage.is_cancelled is True


# Coupure annulée : un autre agent reçoit toujours 403
def test_other_agent_cannot_update_cancelled(other_agent, outage):
    outage.is_cancelled = True
    outage.save()

    response = authenticated_client(other_agent).patch(
        detail_url(outage),
        {"title": "Modification interdite"},
        format="json",
    )

    assert response.status_code == 403


# ROUTE 32 - ANNULATION


# Test 31 - Annulation par l'auteur
def test_owner_cancel(agent, outage, notification_mock):
    response = authenticated_client(agent).post(
        cancel_url(outage),
        {},
        format="json",
    )

    assert response.status_code == 200, response.data

    outage.refresh_from_db()

    assert outage.is_cancelled is True
    assert response.data["is_cancelled"] is True

    notification_mock.assert_called_once_with(
        "scheduled_cancelled",
        outage,
    )


# Test 32 - Annulation par un administrateur
def test_admin_cancel(admin, outage, notification_mock):
    response = authenticated_client(admin).post(
        cancel_url(outage),
        {},
        format="json",
    )

    assert response.status_code == 200

    outage.refresh_from_db()

    assert outage.is_cancelled is True


# Test 33 - Annulation interdite à un autre agent
def test_other_agent_cannot_cancel(
    other_agent,
    outage,
    notification_mock,
):
    response = authenticated_client(other_agent).post(
        cancel_url(outage),
        {},
        format="json",
    )

    assert response.status_code == 403

    outage.refresh_from_db()

    assert outage.is_cancelled is False

    notification_mock.assert_not_called()


# Test 34 - Pas de double notification
def test_cancel_twice(agent, outage, notification_mock):
    client = authenticated_client(agent)

    first = client.post(cancel_url(outage), {}, format="json")
    second = client.post(cancel_url(outage), {}, format="json")

    assert first.status_code == 200
    assert second.status_code == 200

    notification_mock.assert_called_once_with(
        "scheduled_cancelled",
        outage,
    )


# Test 35 - Annulation sans authentification
def test_cancel_without_auth(outage):
    response = APIClient().post(
        cancel_url(outage),
        {},
        format="json",
    )

    assert response.status_code == 401


# Test 36 - Annulation par un citoyen interdite
def test_citizen_cannot_cancel(citizen, outage):
    response = authenticated_client(citizen).post(
        cancel_url(outage),
        {},
        format="json",
    )

    assert response.status_code == 403

    outage.refresh_from_db()

    assert outage.is_cancelled is False
