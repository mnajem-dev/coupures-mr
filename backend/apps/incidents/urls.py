"""Routes des incidents — responsable : Khyarhom."""

from django.urls import path

from .incident_views import (
    IncidentConfirmationView,
    IncidentDetailView,
    IncidentEventListView,
    IncidentListView,
)
from .moderation_views import (
    ModerationReportListView,
    ModerationReportRejectView,
    ModerationUserBlockView,
)
from .scheduled_views import (
    ScheduledOutageCancelView,
    ScheduledOutageDetailView,
    ScheduledOutageListCreateView,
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
    # ISSUE 27 - COUPURES PROGRAMMÉES
    # 28 et 30 - Liste et création
    path(
        "scheduled-outages/",
        ScheduledOutageListCreateView.as_view(),
        name="scheduled-outage-list-create",
    ),
    # 29 et 31 - Détail et modification
    path(
        "scheduled-outages/<int:id>/",
        ScheduledOutageDetailView.as_view(),
        name="scheduled-outage-detail",
    ),
    # 32 - Annulation d'une coupure programmée
    path(
        "scheduled-outages/<int:id>/cancel/",
        ScheduledOutageCancelView.as_view(),
        name="scheduled-outage-cancel",
    ),
    # ISSUE 28 - MODÉRATION ET ANTI-ABUS
    # 33 - Liste des signalements à modérer
    path(
        "moderation/reports/",
        ModerationReportListView.as_view(),
        name="moderation-report-list",
    ),
    # 34 - Rejeter un signalement
    path(
        "moderation/reports/<int:id>/reject/",
        ModerationReportRejectView.as_view(),
        name="moderation-report-reject",
    ),
    # 35 - Bloquer un utilisateur
    path(
        "moderation/users/<int:id>/block/",
        ModerationUserBlockView.as_view(),
        name="moderation-user-block",
    ),
]
