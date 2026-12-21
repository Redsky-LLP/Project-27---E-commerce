import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [("accounts", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="Category",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120)),
                ("slug", models.SlugField(max_length=100)),
                ("revision", models.PositiveIntegerField(default=1)),
                ("parent", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="children", to="catalogue.category")),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantstore")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["store", "slug"], name="cat_unique_slug"),
                models.CheckConstraint(condition=~models.Q(id=models.F("parent_id")), name="cat_no_self_parent"),
            ]},
        ),
        migrations.CreateModel(
            name="Collection",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120)),
                ("slug", models.SlugField(max_length=100)),
                ("revision", models.PositiveIntegerField(default=1)),
                ("category", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="catalogue.category")),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantstore")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["store", "slug"], name="coll_unique_slug"),
            ]},
        ),
        migrations.CreateModel(
            name="AttributeDefinition",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.SlugField(max_length=48)),
                ("label", models.CharField(max_length=120)),
                ("kind", models.CharField(choices=[("text", "Text"), ("integer", "Integer"), ("decimal", "Decimal"), ("boolean", "Boolean")], max_length=12)),
                ("revision", models.PositiveIntegerField(default=1)),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantstore")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["store", "code"], name="attr_unique_code"),
                models.CheckConstraint(condition=models.Q(kind__in=["text", "integer", "decimal", "boolean"]), name="attr_valid_kind"),
            ]},
        ),
        migrations.CreateModel(
            name="Product",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=160)),
                ("slug", models.SlugField(max_length=100)),
                ("description", models.TextField(blank=True, max_length=2000)),
                ("attributes", models.JSONField(blank=True, default=dict)),
                ("state", models.CharField(choices=[("draft", "Draft"), ("published", "Published"), ("archived", "Archived")], default="draft", max_length=12)),
                ("revision", models.PositiveIntegerField(default=1)),
                ("category", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="catalogue.category")),
                ("collections", models.ManyToManyField(blank=True, related_name="products", to="catalogue.collection")),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantstore")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["store", "slug"], name="product_unique_slug"),
                models.CheckConstraint(condition=models.Q(state="draft"), name="product_draft_only"),
            ]},
        ),
        migrations.CreateModel(
            name="Variant",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("sku", models.CharField(max_length=64)),
                ("label", models.CharField(max_length=120)),
                ("attributes", models.JSONField(blank=True, default=dict)),
                ("sellable", models.BooleanField(default=False)),
                ("revision", models.PositiveIntegerField(default=1)),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="variants", to="catalogue.product")),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantstore")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["store", "sku"], name="variant_unique_sku"),
                models.CheckConstraint(condition=models.Q(sku__regex=r"^[A-Z0-9][A-Z0-9._-]{0,63}$"), name="variant_normalized_sku"),
                models.CheckConstraint(condition=models.Q(sellable=False), name="variant_not_sellable"),
            ]},
        ),
        migrations.CreateModel(
            name="CatalogueChange",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("operation_id", models.UUIDField()),
                ("action", models.CharField(max_length=40)),
                ("fingerprint", models.CharField(max_length=64)),
                ("target_id", models.PositiveBigIntegerField()),
                ("expected_revision", models.PositiveIntegerField()),
                ("result_revision", models.PositiveIntegerField()),
                ("before", models.JSONField(default=dict)),
                ("after", models.JSONField(default=dict)),
                ("recorded_at", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantmembership")),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantstore")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["actor", "operation_id"], name="cat_unique_operation"),
            ]},
        ),
    ]
