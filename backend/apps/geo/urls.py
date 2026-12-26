"""Routes de quartiers — responsable : Oussama."""

from django.urls import path

from .views import NeighborhoodDetailView, NeighborhoodListView, NeighborhoodLocateView

urlpatterns = [
    # 14 - Liste des quartiers
    path("neighborhoods/", NeighborhoodListView.as_view(), name="neighborhood-list"),
    # 15 - Détail d'un quartier
    path("neighborhoods/<int:id>/", NeighborhoodDetailView.as_view(), name="neighborhood-detail"),
    # 16 - Quartier qui contient un point
    path("neighborhoods/locate/", NeighborhoodLocateView.as_view(), name="neighborhood-locate"),
]

# À faire :
#   17 POST   /admin/neighborhoods
#   18 PATCH  /admin/neighborhoods/{id}
#   19 GET    /incidents/map  (GeoJSON)
