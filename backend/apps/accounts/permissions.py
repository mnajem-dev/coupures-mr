"""Permissions communes au backend, d'après la colonne « Qui » de docs/api-contract.md.

    permission_classes = [IsAgentOrAdmin]

| « Qui » dans le contrat    | Classe                    | Routes                 |
| -------------------------- | ------------------------- | ---------------------- |
| Public                     | AllowAny (DRF)            |                        |
| Connecté                   | IsConnected               | 4 à 11, 21, 36 à 38, 44 |
| Citoyen                    | IsCitizen                 | 20, 26                 |
| Agent, Admin               | IsAgentOrAdmin            | 30 à 32                |
| Modérateur, Admin          | IsModeratorOrAdmin        | 33 à 35                |
| Agent, Modérateur, Admin   | IsAgentModeratorOrAdmin   | 27, 42                 |
| Admin                      | IsAdmin                   | 12, 13, 17, 18         |

Toutes répondent 401 sans jeton, 403 `account_blocked` si le compte est bloqué et 403 `forbidden`
si le rôle ne suffit pas. Les règles qui dépendent de l'objet (opérateur de l'agent, auteur) restent
à vérifier dans la vue.
"""

from rest_framework.permissions import IsAuthenticated

from .exceptions import AccountBlocked
from .models import User


class IsConnected(IsAuthenticated):
    """Tout utilisateur connecté dont le compte n'est pas bloqué."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.is_blocked:
            raise AccountBlocked()
        return True


class HasRole(IsConnected):
    """Base des classes par rôle : seuls les rôles de `roles` passent."""

    roles = ()

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role in self.roles


class IsCitizen(HasRole):
    # Les comptes de travail (agent, modérateur, admin) ne signalent pas.
    roles = (User.Role.CITIZEN,)


class IsAgentOrAdmin(HasRole):
    roles = (User.Role.AGENT, User.Role.ADMIN)


class IsModeratorOrAdmin(HasRole):
    roles = (User.Role.MODERATOR, User.Role.ADMIN)


class IsAgentModeratorOrAdmin(HasRole):
    roles = (User.Role.AGENT, User.Role.MODERATOR, User.Role.ADMIN)


class IsAdmin(HasRole):
    roles = (User.Role.ADMIN,)
