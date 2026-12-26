"""Chaque classe de permission laisse passer les rôles du contrat, et seulement eux."""

import pytest
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts import permissions
from apps.accounts.models import User

ALLOWED = {
    permissions.IsConnected: {"citizen", "agent", "moderator", "admin"},
    permissions.IsCitizen: {"citizen"},
    permissions.IsAgentOrAdmin: {"agent", "admin"},
    permissions.IsModeratorOrAdmin: {"moderator", "admin"},
    permissions.IsAgentModeratorOrAdmin: {"agent", "moderator", "admin"},
    permissions.IsAdmin: {"admin"},
}
every_permission = pytest.mark.parametrize("permission", ALLOWED, ids=lambda permission: permission.__name__)


def call(permission, user=None):
    """Passe par une vraie vue et un vrai jeton, pour vérifier aussi la forme de l'erreur."""

    class View(APIView):
        permission_classes = [permission]

        def get(self, request):
            return Response()

    headers = {"HTTP_AUTHORIZATION": f"Bearer {AccessToken.for_user(user)}"} if user else {}
    return View.as_view()(APIRequestFactory().get("/", **headers))


def create_user(role, **extra):
    return User.objects.create_user(phone="36000000", full_name="Test", role=role, **extra)


@pytest.mark.django_db
@every_permission
@pytest.mark.parametrize("role", User.Role.values)
def test_only_the_roles_of_the_contract_pass(permission, role):
    response = call(permission, create_user(role))
    if role in ALLOWED[permission]:
        assert response.status_code == 200
    else:
        assert response.status_code == 403
        assert response.data["error"]["code"] == "forbidden"


@every_permission
def test_a_token_is_required(permission):
    response = call(permission)
    assert response.status_code == 401
    assert response.data["error"]["code"] == "not_authenticated"


@pytest.mark.django_db
@every_permission
@pytest.mark.parametrize("role", User.Role.values)
def test_a_blocked_account_never_passes(permission, role):
    response = call(permission, create_user(role, is_blocked=True))
    assert response.status_code == 403
    assert response.data["error"]["code"] == "account_blocked"
