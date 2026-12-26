"""Routes 1 à 5 du contrat : inscription, connexion, jetons, profil."""

from datetime import timedelta

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.accounts.models import User
from apps.accounts.phones import normalize_phone

REGISTER = "/api/v1/auth/register/"
LOGIN = "/api/v1/auth/login/"
REFRESH = "/api/v1/auth/refresh/"
ME = "/api/v1/auth/me/"

PHONE = "+22236000000"
PASSWORD = "motdepasse-solide-7"
USER_FIELDS = {
    "id",
    "phone",
    "full_name",
    "role",
    "operator",
    "language",
    "reliability",
    "is_blocked",
    "created_at",
}


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user(phone=PHONE, password=PASSWORD, full_name="Aicha Mint Ahmed", language="ar")


@pytest.fixture
def payload():
    return {"phone": PHONE, "password": PASSWORD, "full_name": "Aicha Mint Ahmed", "language": "ar"}


def bearer(token):
    return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


def block(user):
    user.is_blocked = True
    user.save()


def assert_error(response, http_status, code):
    assert response.status_code == http_status, response.data
    assert response.data["error"]["code"] == code


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("36000000", PHONE),
        ("36 00 00 00", PHONE),
        ("0022236000000", PHONE),
        (PHONE, PHONE),
        ("+33612345678", "+33612345678"),
        ("123", None),
        ("abcdefgh", None),
        ("٣٦٠٠٠٠٠٠", PHONE),
    ],
)
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw) == expected


# Route 1
@pytest.mark.django_db
def test_register_returns_a_working_session(client, payload):
    response = client.post(REGISTER, payload, format="json")

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"user", "access", "refresh"}
    assert set(body["user"]) == USER_FIELDS
    assert body["user"]["phone"] == PHONE
    assert body["user"]["role"] == "citizen"
    assert body["user"]["language"] == "ar"
    assert type(body["user"]["reliability"]) is float
    assert body["user"]["created_at"].endswith("Z")
    assert User.objects.get().check_password(PASSWORD)
    assert client.get(ME, **bearer(body["access"])).json() == body["user"]


@pytest.mark.django_db
def test_register_cannot_choose_its_role(client, payload):
    response = client.post(REGISTER, {**payload, "role": "admin", "is_staff": True}, format="json")
    assert response.status_code == 201
    user = User.objects.get()
    assert user.role == User.Role.CITIZEN
    assert not user.is_staff


@pytest.mark.parametrize("phone", [PHONE, "36 00 00 00"])
def test_register_refuses_a_known_phone(client, user, payload, phone):
    assert_error(client.post(REGISTER, {**payload, "phone": phone}, format="json"), 409, "duplicate")
    assert User.objects.count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("phone", "123"),
        ("password", "court"),
        ("password", "password123"),
        ("full_name", "  "),
        ("language", "en"),
    ],
)
def test_register_names_the_invalid_field(client, payload, field, value):
    response = client.post(REGISTER, {**payload, field: value}, format="json")
    assert_error(response, 400, "validation_error")
    assert set(response.data["error"]["fields"]) == {field}
    assert not User.objects.exists()


@pytest.mark.django_db
def test_field_errors_follow_accept_language(client, payload):
    messages = {
        language: str(
            client.post(REGISTER, {**payload, "phone": "123"}, format="json", HTTP_ACCEPT_LANGUAGE=language).data[
                "error"
            ]["fields"]["phone"][0]
        )
        for language in ("fr", "ar")
    }
    assert messages["fr"] != messages["ar"]
    assert "Enter a valid value." not in messages.values()


# Route 2
@pytest.mark.parametrize("phone", [PHONE, "36000000"])
def test_login(client, user, phone):
    response = client.post(LOGIN, {"phone": phone, "password": PASSWORD}, format="json")
    assert response.status_code == 200
    assert set(response.json()) == {"user", "access", "refresh"}
    assert response.json()["user"]["id"] == user.pk


@pytest.mark.parametrize("credentials", [{"password": "mauvais"}, {"phone": "+22236999999"}])
def test_login_refuses_wrong_credentials(client, user, credentials):
    response = client.post(LOGIN, {"phone": PHONE, "password": PASSWORD, **credentials}, format="json")
    assert_error(response, 401, "not_authenticated")


def test_login_refuses_a_blocked_account(client, user):
    block(user)
    assert_error(client.post(LOGIN, {"phone": PHONE, "password": PASSWORD}, format="json"), 403, "account_blocked")
    # Le blocage n'est révélé qu'avec le bon mot de passe.
    assert_error(client.post(LOGIN, {"phone": PHONE, "password": "mauvais"}, format="json"), 401, "not_authenticated")


def test_login_ignores_an_old_token(client, user):
    response = client.post(LOGIN, {"phone": PHONE, "password": PASSWORD}, format="json", **bearer("perime"))
    assert response.status_code == 200


def test_login_works_for_an_account_created_without_the_prefix(client, db):
    """createsuperuser accepte un numéro sans +222."""
    User.objects.create_superuser(phone="36000000", password=PASSWORD, full_name="Admin")
    response = client.post(LOGIN, {"phone": "36000000", "password": PASSWORD}, format="json")
    assert response.status_code == 200
    assert response.json()["user"]["phone"] == PHONE


def test_login_works_for_an_account_saved_before_normalization(client, user):
    User.objects.filter(pk=user.pk).update(phone="36000000")
    assert client.post(LOGIN, {"phone": "36000000", "password": PASSWORD}, format="json").status_code == 200


# Route 3
def test_refresh_returns_a_new_access_token(client, user):
    response = client.post(REFRESH, {"refresh": str(RefreshToken.for_user(user))}, format="json")
    assert response.status_code == 200
    assert set(response.json()) == {"access"}
    assert client.get(ME, **bearer(response.json()["access"])).status_code == 200


def test_refresh_refuses_bad_tokens(client, user):
    expired = RefreshToken.for_user(user)
    expired.set_exp(lifetime=-timedelta(minutes=1))
    for token in ("illisible", str(expired), str(AccessToken.for_user(user))):
        assert_error(client.post(REFRESH, {"refresh": token}, format="json"), 401, "token_expired")
    assert_error(client.post(REFRESH, {}, format="json"), 400, "validation_error")


def test_refresh_checks_the_account(client, user):
    token = str(RefreshToken.for_user(user))
    block(user)
    assert_error(client.post(REFRESH, {"refresh": token}, format="json"), 403, "account_blocked")
    user.delete()
    assert_error(client.post(REFRESH, {"refresh": token}, format="json"), 401, "not_authenticated")


# Routes 4 et 5
def test_me_requires_a_valid_token(client, user):
    assert_error(client.get(ME), 401, "not_authenticated")
    expired = AccessToken.for_user(user)
    expired.set_exp(lifetime=-timedelta(minutes=1))
    assert_error(client.get(ME, **bearer(expired)), 401, "token_expired")


def test_me_refuses_a_blocked_account(client, user):
    token = AccessToken.for_user(user)
    block(user)
    assert_error(client.get(ME, **bearer(token)), 403, "account_blocked")
    assert_error(client.patch(ME, {"language": "fr"}, format="json", **bearer(token)), 403, "account_blocked")


def test_update_me_changes_only_name_and_language(client, user):
    changes = {"full_name": "Aicha", "language": "fr", "role": "admin", "phone": "+22211111111", "reliability": 0}
    response = client.patch(ME, changes, format="json", **bearer(AccessToken.for_user(user)))
    assert response.status_code == 200
    body = response.json()
    assert set(body) == USER_FIELDS
    assert (body["full_name"], body["language"]) == ("Aicha", "fr")
    assert (body["role"], body["phone"], body["reliability"]) == ("citizen", PHONE, 1.0)


def test_update_me_accepts_one_field_and_validates_it(client, user):
    auth = bearer(AccessToken.for_user(user))
    response = client.patch(ME, {"language": "fr"}, format="json", **auth)
    assert response.json()["full_name"] == "Aicha Mint Ahmed"
    response = client.patch(ME, {"language": "en"}, format="json", **auth)
    assert_error(response, 400, "validation_error")
    assert set(response.data["error"]["fields"]) == {"language"}
