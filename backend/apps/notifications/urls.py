"""Routes de notifications — responsable : Oussama."""

from django.urls import path

from .views import NotificationListView, NotificationReadAllView, NotificationReadView

urlpatterns = [
    # 36 - Mes notifications
    path("notifications/", NotificationListView.as_view(), name="notification-list"),
    # 37 - Marquer comme lue
    path("notifications/<int:id>/read/", NotificationReadView.as_view(), name="notification-read"),
    # 38 - Tout marquer comme lu
    path("notifications/read-all/", NotificationReadAllView.as_view(), name="notification-read-all"),
]
