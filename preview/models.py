from django.db import models


class SyntheticListing(models.Model):
    """Seed-only data for proving P00 database and template wiring."""

    sku = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=40)
    price_rupees = models.PositiveIntegerField()

    class Meta:
        ordering = ["category", "sku"]
