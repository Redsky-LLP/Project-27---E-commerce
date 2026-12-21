import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalogue", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="variant", name="currency",
            field=models.CharField(default="INR", max_length=3),
        ),
        migrations.AddField(
            model_name="variant", name="regular_price",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True),
        ),
        migrations.AddField(
            model_name="variant", name="sale_price",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True),
        ),
        migrations.AddField(
            model_name="variant", name="price_revision",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="cataloguechange", name="reason",
            field=models.CharField(blank=True, default="", max_length=240),
        ),
        migrations.RemoveConstraint(model_name="product", name="product_draft_only"),
        migrations.AddConstraint(
            model_name="product",
            constraint=models.CheckConstraint(
                condition=models.Q(state__in=["draft", "published", "archived"]),
                name="product_valid_state",
            ),
        ),
        migrations.RemoveConstraint(model_name="variant", name="variant_not_sellable"),
        migrations.AddConstraint(
            model_name="variant",
            constraint=models.CheckConstraint(condition=models.Q(currency="INR"), name="variant_currency_inr"),
        ),
        migrations.AddConstraint(
            model_name="variant",
            constraint=models.CheckConstraint(
                condition=models.Q(regular_price__isnull=True) | models.Q(regular_price__gt=0),
                name="variant_regular_price_valid",
            ),
        ),
        migrations.AddConstraint(
            model_name="variant",
            constraint=models.CheckConstraint(
                condition=models.Q(sale_price__isnull=True) | (
                    models.Q(regular_price__isnull=False, sale_price__gt=0)
                    & models.Q(sale_price__lt=models.F("regular_price"))
                ),
                name="variant_sale_price_valid",
            ),
        ),
        migrations.AddConstraint(
            model_name="variant",
            constraint=models.CheckConstraint(
                condition=models.Q(sellable=False) | models.Q(
                    regular_price__isnull=False, regular_price__gt=0, price_revision__gt=0,
                ),
                name="variant_sellable_priced",
            ),
        ),
        migrations.CreateModel(
            name="ProductMedia",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("storage_key", models.CharField(choices=[("chair.png", "Synthetic chair illustration"), ("shirt.png", "Synthetic shirt illustration")], max_length=64)),
                ("media_type", models.CharField(default="image/png", max_length=20)),
                ("alt_text", models.CharField(max_length=180)),
                ("status", models.CharField(choices=[("ready", "Ready"), ("retired", "Retired")], default="ready", max_length=10)),
                ("revision", models.PositiveIntegerField(default=1)),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="media", to="catalogue.product")),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantstore")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["product", "storage_key"], name="media_unique_product_key"),
                models.CheckConstraint(condition=models.Q(storage_key__in=["chair.png", "shirt.png"]), name="media_synthetic_key"),
                models.CheckConstraint(condition=models.Q(media_type="image/png"), name="media_png_only"),
                models.CheckConstraint(condition=models.Q(status__in=["ready", "retired"]), name="media_valid_status"),
            ]},
        ),
    ]
