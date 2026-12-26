from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied


class Duplicate(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Cet élément existe déjà."
    default_code = "duplicate"


class AccountBlocked(PermissionDenied):
    default_detail = "Votre compte est bloqué."
    default_code = "account_blocked"
