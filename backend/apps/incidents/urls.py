"""Routes des incidents — responsable : Khyarhom."""

from django.urls import path

from .incident_views import (
    IncidentConfirmationView,
    IncidentDetailView,
    IncidentEventListView,
    IncidentListView,
)
from .status_views import IncidentStatusView
from .views import MyReportsView, ReportCreateView, ReportDetailView

urlpatterns = [
    # ISSUE 11 - SIGNALEMENTS
    # 20 - Créer un signalement
    path(
        "reports/",
        ReportCreateView.as_view(),
        name="report-create",
    ),
    # 21 - Mes signalements
    path(
        "reports/mine/",
        MyReportsView.as_view(),
        name="my-reports",
    ),
    # 22 - Détail d'un signalement
    path(
        "reports/<int:id>/",
        ReportDetailView.as_view(),
        name="report-detail",
    ),
    # ISSUE 12 - INCIDENTS
    # 23 - Liste des incidents
    path(
        "incidents/",
        IncidentListView.as_view(),
        name="incident-list",
    ),
    # 24 - Détail d'un incident
    path(
        "incidents/<int:id>/",
        IncidentDetailView.as_view(),
        name="incident-detail",
    ),
    # 25 - Historique d'un incident
    path(
        "incidents/<int:id>/events/",
        IncidentEventListView.as_view(),
        name="incident-events",
    ),
    # 26 - Confirmation citoyenne
    path(
        "incidents/<int:id>/confirmations/",
        IncidentConfirmationView.as_view(),
        name="incident-confirmation",
    ),
    # ISSUE 13 - CYCLE DE VIE
    # 27 - Changer le statut d'un incident
    path(
        "incidents/<int:id>/status/",
        IncidentStatusView.as_view(),
        name="incident-status",
    ),
]

# À faire :
#   28 GET    /scheduled-outages
#   29 GET    /scheduled-outages/{id}
#   30 POST   /scheduled-outages
#   31 PATCH  /scheduled-outages/{id}
#   32 POST   /scheduled-outages/{id}/cancel
#   33 GET    /moderation/reports
#   34 POST   /moderation/reports/{id}/reject
#   35 POST   /moderation/users/{id}/block
