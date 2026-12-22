from django.db import migrations, models
from django.db.models import F, Q


class Migration(migrations.Migration):
    dependencies = [("catalogue", "0004_stock_ledger")]

    operations = [
        # Existing P01 proposed reductions remain inactive: both new fields
        # are nullable with no activation default and no data rewrite.
        migrations.AddField(
            model_name="variant", name="sale_starts_at",
            field=models.DateTimeField(null=True, blank=True),
        ),
        migrations.AddField(
            model_name="variant", name="sale_ends_at",
            field=models.DateTimeField(null=True, blank=True),
        ),
        migrations.AddConstraint(
            model_name="variant",
            constraint=models.CheckConstraint(
                condition=Q(sale_starts_at__isnull=True, sale_ends_at__isnull=True) | Q(
                    sale_starts_at__isnull=False, sale_ends_at__isnull=False,
                    sale_ends_at__gt=F("sale_starts_at"), sale_price__isnull=False,
                    sale_price__gt=0, regular_price__isnull=False, regular_price__gt=0,
                    sale_price__lt=F("regular_price"), price_revision__gt=0,
                ),
                name="variant_valid_sale_window",
            ),
        ),
    ]
