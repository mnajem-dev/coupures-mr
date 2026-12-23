"""Charge les contours des quartiers depuis un fichier GeoJSON.

python manage.py load_neighborhoods
python manage.py load_neighborhoods --file autre_source.geojson

La commande peut être relancée sans créer de doublon : un quartier est reconnu par sa ville et
son nom français, et son contour est remplacé par celui du fichier.
"""

import json
from pathlib import Path

from django.contrib.gis.gdal import GDALException
from django.contrib.gis.geos import GEOSException, GEOSGeometry, MultiPolygon
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.geo.models import Neighborhood

DEFAULT_FILE = Path(__file__).resolve().parents[2] / "data" / "neighborhoods.geojson"


def parse_area(geometry):
    """Renvoie un MultiPolygon valide, ou lève ValueError."""
    try:
        area = GEOSGeometry(json.dumps(geometry), srid=4326)
    except (GDALException, GEOSException, ValueError) as error:
        raise ValueError("géométrie illisible") from error
    if area.geom_type == "Polygon":
        area = MultiPolygon(area, srid=4326)
    if area.geom_type != "MultiPolygon":
        raise ValueError(f"Polygon ou MultiPolygon attendu, reçu {area.geom_type}")
    if area.empty or not area.valid:
        raise ValueError(f"contour invalide ({area.valid_reason})")
    return area


def center_of(area):
    """Centre du quartier, toujours à l'intérieur : il sert de position à un signalement sans GPS."""
    centroid = area.centroid
    return centroid if area.contains(centroid) else area.point_on_surface


class Command(BaseCommand):
    help = "Charge ou met à jour les quartiers depuis un fichier GeoJSON."

    def add_arguments(self, parser):
        parser.add_argument("--file", type=Path, default=DEFAULT_FILE, help="fichier GeoJSON à charger")

    @transaction.atomic
    def handle(self, *args, **options):
        path = options["file"]
        try:
            features = json.loads(path.read_text(encoding="utf-8"))["features"]
        except OSError as error:
            raise CommandError(f"Impossible de lire {path} : {error}") from error
        except (ValueError, KeyError, TypeError) as error:
            raise CommandError(f"{path} n'est pas une FeatureCollection GeoJSON.") from error

        created_count = 0
        for position, feature in enumerate(features, start=1):
            try:
                properties = feature["properties"]
                area = parse_area(feature["geometry"])
                _, created = Neighborhood.objects.update_or_create(
                    city=properties.get("city", "Nouakchott"),
                    name_fr=properties["name_fr"],
                    defaults={
                        "name_ar": properties["name_ar"],
                        "moughataa": properties["moughataa"],
                        "area": area,
                        "center": center_of(area),
                    },
                )
            except KeyError as error:
                raise CommandError(f"Quartier n°{position} : champ {error} manquant.") from error
            except ValueError as error:
                raise CommandError(f"Quartier n°{position} : {error}.") from error
            created_count += created

        self.stdout.write(
            self.style.SUCCESS(f"{created_count} quartier(s) créé(s), {len(features) - created_count} mis à jour.")
        )
