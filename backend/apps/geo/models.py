"""Quartiers — responsable : Oussama."""

from django.contrib.gis.db import models


class Neighborhood(models.Model):
    name_fr = models.CharField(max_length=100)
    name_ar = models.CharField(max_length=100)
    moughataa = models.CharField(max_length=100)
    city = models.CharField(max_length=60, default="Nouakchott")
    area = models.MultiPolygonField(srid=4326)
    center = models.PointField(srid=4326)

    class Meta:
        ordering = ["city", "name_fr"]

    def __str__(self):
        return self.name_fr
