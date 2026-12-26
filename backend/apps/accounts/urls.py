"""Routes de comptes — responsable : Nane."""

from django.urls import path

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
]

# À faire :
#   6  POST   /devices
#   7  DELETE /devices/{id}
#   8  GET    /subscriptions
#   9  POST   /subscriptions
#   10 PATCH  /subscriptions/{id}
#   11 DELETE /subscriptions/{id}
#   12 GET    /admin/users
#   13 PATCH  /admin/users/{id}
