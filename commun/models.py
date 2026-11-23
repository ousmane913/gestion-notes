from django.db import models


class Horodatage(models.Model):
    """Colonnes created_at / updated_at communes à presque toutes les tables."""
    created_at = models.DateTimeField(null=True, blank=True, auto_now_add=True)
    updated_at = models.DateTimeField(null=True, blank=True, auto_now=True)

    class Meta:
        abstract = True
