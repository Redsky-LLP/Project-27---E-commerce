import uuid
import django.db.models.deletion
from django.db import migrations, models
from django.db.models import F, Q


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial"), ("catalogue", "0007_delivery_rules")]

    operations = [
        migrations.CreateModel(
            name="ShopCart",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantstore")),
                ("session_binding", models.CharField(max_length=64)),
                ("revision", models.PositiveIntegerField(default=0)),
                ("pin", models.CharField(blank=True, default="", max_length=6)),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["store", "session_binding"], name="shop_cart_session_once"),
                models.CheckConstraint(condition=Q(session_binding__regex="^[0-9a-f]{64}$"), name="shop_cart_binding_shape"),
                models.CheckConstraint(condition=Q(pin="") | Q(pin__regex="^[0-9]{6}$"), name="shop_cart_pin_shape"),
            ]},
        ),
        migrations.CreateModel(
            name="ShopCartLine",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("cart", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="catalogue.shopcart")),
                ("variant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalogue.variant")),
                ("reference", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("quantity", models.PositiveSmallIntegerField()),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["cart", "variant"], name="shop_cart_variant_once"),
                models.CheckConstraint(condition=Q(quantity__gte=1, quantity__lte=99), name="shop_cart_quantity_bounds"),
            ]},
        ),
        migrations.CreateModel(
            name="ShopCartChange",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("cart", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="catalogue.shopcart")),
                ("operation_id", models.UUIDField()),
                ("request_hash", models.CharField(max_length=64)),
                ("expected_revision", models.PositiveIntegerField()),
                ("result_revision", models.PositiveIntegerField()),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["cart", "operation_id"], name="shop_cart_operation_once"),
                models.UniqueConstraint(fields=["cart", "result_revision"], name="shop_cart_revision_once"),
                models.CheckConstraint(condition=Q(result_revision=F("expected_revision") + 1), name="shop_cart_change_revision"),
            ]},
        ),
    ]
