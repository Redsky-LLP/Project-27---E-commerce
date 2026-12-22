import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [("catalogue", "0005_sale_window")]

    operations = [
        *[
            migrations.AddField(
                model_name=model, name=field,
                field=models.CharField(max_length=160, blank=True, default=""),
            )
            for model in ("category", "product")
            for field in ("seo_title", "seo_description")
        ],
        migrations.CreateModel(
            name="PublicSlugAlias",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("namespace", models.CharField(choices=[("product", "Product"), ("category", "Category")], max_length=8)),
                ("slug", models.SlugField(max_length=100)),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantstore")),
                ("product", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                                               related_name="public_aliases", to="catalogue.product")),
                ("category", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                                                related_name="public_aliases", to="catalogue.category")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=("store", "namespace", "slug"), name="public_alias_unique_slug"),
                models.CheckConstraint(
                    condition=Q(namespace="product", product__isnull=False, category__isnull=True)
                    | Q(namespace="category", category__isnull=False, product__isnull=True),
                    name="public_alias_valid_target",
                ),
            ]},
        ),
    ]
