"""Les codes d'erreur sont ceux du contrat v1.0 (docs/api-contract.md)."""

import pytest
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken

from config.exceptions import InvalidTransition


def call(exc):
    """Passe par une vraie vue DRF : une exception non gérée remonterait dans le test (500 en production)."""

    @api_view(["GET"])
    @permission_classes([])
    def view(request):
        raise exc

    return view(APIRequestFactory().get("/"))


@pytest.mark.parametrize(
    ("exc", "status", "code"),
    [
        (exceptions.ValidationError({"phone": ["Requis."]}), 400, "validation_error"),
        (exceptions.ParseError(), 400, "validation_error"),
        (exceptions.NotAuthenticated(), 401, "not_authenticated"),
        (AuthenticationFailed("Utilisateur introuvable", code="user_not_found"), 401, "not_authenticated"),
        (InvalidToken(), 401, "token_expired"),
        (exceptions.PermissionDenied(), 403, "forbidden"),
        (DjangoPermissionDenied(), 403, "forbidden"),
        (exceptions.PermissionDenied("Compte bloqué.", code="account_blocked"), 403, "account_blocked"),
        (exceptions.NotFound(), 404, "not_found"),
        (Http404(), 404, "not_found"),
        (exceptions.MethodNotAllowed("GET"), 405, "method_not_allowed"),
        (InvalidTransition(), 409, "invalid_transition"),
        (exceptions.Throttled(wait=60), 429, "rate_limited"),
    ],
)
def test_error_codes_follow_the_contract(exc, status, code):
    response = call(exc)
    assert response.status_code == status
    error = response.data["error"]
    assert error["code"] == code
    assert error["message"]
    assert set(error) == {"code", "message", "fields"}


def test_validation_error_lists_the_fields():
    error = call(exceptions.ValidationError({"phone": ["Requis."]})).data["error"]
    assert error["fields"] == {"phone": ["Requis."]}


def test_validation_error_without_field_has_a_readable_message():
    error = call(exceptions.ValidationError("Signalement trop ancien.")).data["error"]
    assert error == {"code": "validation_error", "message": "Signalement trop ancien.", "fields": {}}


def test_invalid_transition_keeps_its_message():
    message = "Un incident résolu ne peut pas être pris en charge."
    assert call(InvalidTransition(message)).data["error"]["message"] == message


def test_an_unreadable_token_is_reported_as_expired():
    @api_view(["GET"])
    @permission_classes([IsAuthenticated])
    def view(request):
        return Response()

    response = view(APIRequestFactory().get("/", HTTP_AUTHORIZATION="Bearer illisible"))
    assert response.status_code == 401
    assert response.data["error"]["code"] == "token_expired"
