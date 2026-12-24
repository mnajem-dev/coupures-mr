"""Routes des incidents — responsable : Khyarhom."""

from django.urls import path

from .views import MyReportsView, ReportCreateView, ReportDetailView

urlpatterns = [
    # 20 - Créer un signalement
    path("reports/", ReportCreateView.as_view(), name="report-create"),
    # 21 - Mes signalements
    path("reports/mine/", MyReportsView.as_view(), name="my-reports"),
    # 22 - Détail d'un signalement
    path("reports/<int:id>/", ReportDetailView.as_view(), name="report-detail"),
]

# À faire :
#   23 GET    /incidents
#   24 GET    /incidents/{id}
#   25 GET    /incidents/{id}/events
#   26 POST   /incidents/{id}/confirmations
#   27 PATCH  /incidents/{id}/status
#   28 GET    /scheduled-outages
#   29 GET    /scheduled-outages/{id}
#   30 POST   /scheduled-outages
#   31 PATCH  /scheduled-outages/{id}
#   32 POST   /scheduled-outages/{id}/cancel
#   33 GET    /moderation/reports
#   34 POST   /moderation/reports/{id}/reject
#   35 POST   /moderation/users/{id}/block
