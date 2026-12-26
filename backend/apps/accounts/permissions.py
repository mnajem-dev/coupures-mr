from rest_framework.permissions import IsAuthenticated

from .exceptions import AccountBlocked


class IsConnected(IsAuthenticated):
    """« Connecté » dans le contrat : 401 sans jeton, 403 `account_blocked` si le compte est bloqué."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.is_blocked:
            raise AccountBlocked()
        return True
