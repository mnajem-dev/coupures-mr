"""Toutes les erreurs de l'API ont la même forme :

{"error": {"code": "...", "message": "...", "fields": {...}}}
"""

from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    fields = {}
    if isinstance(data, dict) and "detail" not in data:
        fields = data
        message = "Données invalides."
    elif isinstance(data, dict):
        message = str(data.get("detail"))
    else:
        message = str(data)

    code = getattr(exc, "default_code", "error")
    if hasattr(exc, "get_codes"):
        codes = exc.get_codes()
        if isinstance(codes, str):
            code = codes
        elif fields:
            code = "invalid"

    response.data = {"error": {"code": code, "message": message, "fields": fields}}
    return response


class InvalidTransition(Exception):
    """Levée quand un incident ne peut pas passer au statut demandé (renvoyée en 409)."""
