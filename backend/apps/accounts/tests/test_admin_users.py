"""Routes 12 et 13 du contrat : administration des utilisateurs."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User

USERS = "/api/v1/admin/users/"
FIELDS = {
    "id",
    "phone",
    "full_name",
    "role",
    "operator",
    "language",
    "reliability",
    "is_blocked",
    "blocked_reason",
    "created_at",
}


def make_user(phone, full_name="Test", **extra):
    return User.objects.create_user(phone=phone, full_name=full_name, **extra)


def client_for(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def admin(db):
    return make_user("36000000", "Admin Principal", role="admin")


@pytest.fixture
def client(admin):
    return client_for(admin)


@pytest.fixture
def citizen(db):
    return make_user("36000001", "Aicha Mint Ahmed")


@pytest.fixture
def agent(db):
    return make_user("46000002", "Sidi Ould Salem", role="agent", operator="somelec")


def patch(client, user, **changes):
    return client.patch(f"{USERS}{user.pk}/", changes, format="json")


def assert_error(response, http_status, code, *fields):
    assert response.status_code == http_status, response.data
    assert response.data["error"]["code"] == code
    assert set(response.data["error"]["fields"]) == set(fields)


@pytest.mark.parametrize("role", ["citizen", "agent", "moderator"])
def test_only_admins_have_access(citizen, role):
    client = client_for(make_user("36000009", role=role))
    assert_error(client.get(USERS), 403, "forbidden")
    assert_error(patch(client, citizen, role="admin"), 403, "forbidden")
    assert_error(patch(APIClient(), citizen, role="admin"), 401, "not_authenticated")
    citizen.refresh_from_db()
    assert citizen.role == "citizen"


# Route 12
def test_list_is_paginated_newest_first(client, admin, citizen, agent):
    body = client.get(USERS, {"page_size": 2}).json()
    assert set(body) == {"count", "next", "previous", "results"}
    assert body["count"] == 3
    assert [user["id"] for user in body["results"]] == [agent.pk, citizen.pk]
    assert set(body["results"][0]) == FIELDS


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ({"role": "agent"}, ["Sidi Ould Salem"]),
        ({"search": "aicha"}, ["Aicha Mint Ahmed"]),
        ({"search": "46 00 00 02"}, ["Sidi Ould Salem"]),
        ({"search": "+22236000001"}, ["Aicha Mint Ahmed"]),
        ({"search": "٣٦٠٠٠٠٠١"}, ["Aicha Mint Ahmed"]),
        ({"search": "3600", "role": "citizen"}, ["Aicha Mint Ahmed"]),
        ({"search": "personne"}, []),
        ({"search": ""}, ["Sidi Ould Salem", "Aicha Mint Ahmed", "Admin Principal"]),
    ],
)
def test_filters(client, citizen, agent, query, expected):
    assert [user["full_name"] for user in client.get(USERS, query).json()["results"]] == expected


def test_an_unknown_role_is_refused(client):
    assert_error(client.get(USERS, {"role": "roi"}), 400, "validation_error", "role")


# Route 13
def test_promote_a_citizen_to_agent(client, citizen):
    response = patch(client, citizen, role="agent", operator="snde")
    assert response.status_code == 200
    assert set(response.json()) == FIELDS
    citizen.refresh_from_db()
    assert (citizen.role, citizen.operator) == ("agent", "snde")


def test_an_agent_needs_an_operator(client, citizen, agent):
    assert_error(patch(client, citizen, role="agent"), 400, "validation_error", "operator")
    assert_error(patch(client, agent, operator=None), 400, "validation_error", "operator")
    assert patch(client, agent, operator="snde").json()["operator"] == "snde"


def test_only_an_agent_has_an_operator(client, citizen, agent):
    assert_error(patch(client, citizen, operator="snde"), 400, "validation_error", "operator")
    response = patch(client, agent, role="moderator")
    assert (response.json()["role"], response.json()["operator"]) == ("moderator", None)


def test_unblocking_clears_the_reason(client, citizen):
    User.objects.filter(pk=citizen.pk).update(is_blocked=True, blocked_reason="Faux signalements")
    # Un autre changement garde le blocage et son motif.
    assert patch(client, citizen, role="moderator").json()["blocked_reason"] == "Faux signalements"
    body = patch(client, citizen, is_blocked=False).json()
    assert (body["is_blocked"], body["blocked_reason"]) == (False, None)
    citizen.refresh_from_db()
    assert (citizen.is_blocked, citizen.blocked_reason) == (False, None)


def test_block_a_user(client, citizen):
    assert patch(client, citizen, is_blocked=True).json()["is_blocked"] is True
    assert_error(client_for(User.objects.get(pk=citizen.pk)).get("/api/v1/auth/me/"), 403, "account_blocked")


def test_an_admin_cannot_lose_their_own_access(client, admin):
    assert_error(patch(client, admin, role="citizen"), 403, "forbidden")
    assert_error(patch(client, admin, is_blocked=True), 403, "forbidden")
    admin.refresh_from_db()
    assert (admin.role, admin.is_blocked) == ("admin", False)


def test_an_admin_is_demoted_before_being_blocked(client):
    other = make_user("36000008", role="admin")
    assert_error(patch(client, other, is_blocked=True), 403, "forbidden")
    body = patch(client, other, role="citizen", is_blocked=True).json()
    assert (body["role"], body["is_blocked"]) == ("citizen", True)


def test_a_superuser_cannot_be_blocked(client):
    root = User.objects.create_superuser(phone="36000007", full_name="Root")
    assert_error(patch(client, root, role="citizen", is_blocked=True), 403, "forbidden")


def test_other_fields_are_ignored(client, citizen):
    body = patch(client, citizen, phone="+22299999999", reliability=0, blocked_reason="x").json()
    assert (body["phone"], body["reliability"], body["blocked_reason"]) == ("+22236000001", 1.0, None)


def test_invalid_values_and_unknown_user(client, citizen):
    assert_error(patch(client, citizen, role="roi"), 400, "validation_error", "role")
    assert_error(client.patch(f"{USERS}999999/", {"role": "admin"}, format="json"), 404, "not_found")
