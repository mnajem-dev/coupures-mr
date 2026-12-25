"""Toutes les erreurs de l'API ont la même forme :

{"error": {"code": "...", "message": "...", "fields": {...}}}

`code` prend une des valeurs du tableau « code » de docs/api-contract.md.
"""

from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.views import exception_handler

CONTRACT_CODES = {
    "validation_error",
    "not_authenticated",
    "token_expired",
    "forbidden",
    "account_blocked",
    "not_found",
    "invalid_transition",
    "duplicate",
    "rate_limited",
}

CODE_BY_STATUS = {
    status.HTTP_400_BAD_REQUEST: "validation_error",
    status.HTTP_401_UNAUTHORIZED: "not_authenticated",
    status.HTTP_403_FORBIDDEN: "forbidden",
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_429_TOO_MANY_REQUESTS: "rate_limited",
}


class InvalidTransition(APIException):
    """Levée quand un incident ne peut pas passer au statut demandé (renvoyée en 409)."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "Changement de statut interdit."
    default_code = "invalid_transition"


def contract_code(exc, status_code):
    """Un code du contrat donné par la vue est gardé ; sinon le code HTTP décide."""
    code = exc.get_codes() if isinstance(exc, APIException) else None
    if isinstance(code, str) and code in CONTRACT_CODES:
        return code
    # simplejwt utilise le même code pour un jeton expiré et un jeton illisible.
    if getattr(exc, "default_code", None) == "token_not_valid":
        return "token_expired"
    # Les cas absents du contrat (405, 415…) gardent le code de DRF.
    return CODE_BY_STATUS.get(status_code) or getattr(exc, "default_code", "error")


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    fields = {}
    if isinstance(exc, ValidationError):
        if isinstance(data, dict):
            fields = data
            message = "Données invalides."
        else:
            message = " ".join(str(item) for item in data)
    else:
        message = str(data["detail"])

    code = contract_code(exc, response.status_code)
    response.data = {"error": {"code": code, "message": message, "fields": fields}}
    return response
