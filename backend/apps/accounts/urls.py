"""Routes de comptes — responsable : Nane."""

from django.urls import path

from .admin_views import AdminUserDetailView, AdminUserListView
from .subscription_views import DeviceCreateView, DeviceDeleteView, SubscriptionDetailView, SubscriptionListView
from .views import LoginView, MeView, RefreshView, RegisterView

urlpatterns = [
    # 1 - Inscription
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    # 2 - Connexion
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    # 3 - Rafraîchir le jeton d'accès
    path("auth/refresh/", RefreshView.as_view(), name="auth-refresh"),
    # 4 et 5 - Lire et modifier mon profil
    path("auth/me/", MeView.as_view(), name="auth-me"),
    # 6 - Enregistrer un téléphone
    path("devices/", DeviceCreateView.as_view(), name="device-create"),
    # 7 - Oublier un téléphone
    path("devices/<int:id>/", DeviceDeleteView.as_view(), name="device-delete"),
    # 8 et 9 - Mes abonnements, s'abonner
    path("subscriptions/", SubscriptionListView.as_view(), name="subscription-list"),
    # 10 et 11 - Modifier un abonnement, se désabonner
    path("subscriptions/<int:id>/", SubscriptionDetailView.as_view(), name="subscription-detail"),
    # 12 - Liste des utilisateurs
    path("admin/users/", AdminUserListView.as_view(), name="admin-user-list"),
    # 13 - Changer le rôle, l'opérateur ou le blocage
    path("admin/users/<int:id>/", AdminUserDetailView.as_view(), name="admin-user-detail"),
]
