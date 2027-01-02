"""Routes de statistiques — responsable : Oussama."""

from django.urls import path

from .views import EstimateView, ExportView, HoursView, NeighborhoodRankingView, OverviewView

urlpatterns = [
    # 39 - Chiffres par type
    path("stats/overview/", OverviewView.as_view(), name="stats-overview"),
    # 40 - Classement des quartiers
    path("stats/neighborhoods/", NeighborhoodRankingView.as_view(), name="stats-neighborhoods"),
    # 41 - Coupures par heure de la journée
    path("stats/hours/", HoursView.as_view(), name="stats-hours"),
    # 42 - Export CSV
    path("stats/export.csv/", ExportView.as_view(), name="stats-export"),
    # 43 - Fin estimée d'une coupure
    path("incidents/<int:id>/estimate/", EstimateView.as_view(), name="incident-estimate"),
]
