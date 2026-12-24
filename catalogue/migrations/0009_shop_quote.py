import uuid
from decimal import Decimal

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import F, Q


class Migration(migrations.Migration):
    dependencies = [("catalogue", "0008_shop_cart")]

    operations = [
        migrations.CreateModel(
            name="ShopQuote",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("cart", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalogue.shopcart")),
                ("reference", models.UUIDField(default=uuid.uuid4, unique=True, editable=False)),
                ("version", models.PositiveIntegerField()),
                ("cart_revision", models.PositiveIntegerField()),
                ("basis_hash", models.CharField(max_length=64)),
                ("policy_version", models.CharField(max_length=40)),
                ("currency", models.CharField(default="INR", max_length=3)),
                ("lines", models.JSONField()),
                ("regular_subtotal", models.DecimalField(decimal_places=2, max_digits=18)),
                ("discount", models.DecimalField(decimal_places=2, max_digits=18)),
                ("subtotal", models.DecimalField(decimal_places=2, max_digits=18)),
                ("delivery_fee", models.DecimalField(decimal_places=2, max_digits=18)),
                ("additional_tax", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18)),
                ("total", models.DecimalField(decimal_places=2, max_digits=18)),
                ("eta_days", models.PositiveSmallIntegerField()),
                ("issued_at", models.DateTimeField()),
                ("expires_at", models.DateTimeField()),
                ("confirmed_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["cart", "version"], name="shop_quote_version_once"),
                models.CheckConstraint(condition=Q(version__gte=1, cart_revision__gte=1), name="shop_quote_version_positive"),
                models.CheckConstraint(condition=Q(currency="INR", regular_subtotal__gt=0, discount__gte=0,
                    subtotal__gt=0, delivery_fee__gte=0, additional_tax=0, total__gt=0, eta_days__lte=365), name="shop_quote_component_bounds"),
                models.CheckConstraint(condition=Q(subtotal=F("regular_subtotal") - F("discount"),
                    total=F("subtotal") + F("delivery_fee") + F("additional_tax")), name="shop_quote_arithmetic"),
                models.CheckConstraint(condition=Q(expires_at__gt=F("issued_at")), name="shop_quote_expiry"),
                models.CheckConstraint(condition=Q(confirmed_at__isnull=True) | Q(
                    confirmed_at__gte=F("issued_at"), confirmed_at__lt=F("expires_at")), name="shop_quote_confirm_time"),
            ]},
        ),
        migrations.CreateModel(
            name="ShopQuoteCommand",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("cart", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalogue.shopcart")),
                ("operation_id", models.UUIDField()),
                ("request_hash", models.CharField(max_length=64)),
                ("quote", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalogue.shopquote")),
                ("outcome", models.CharField(max_length=12)),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["cart", "operation_id"], name="shop_quote_command_once"),
                models.CheckConstraint(condition=Q(outcome__in=["issued", "confirmed", "requote"]), name="shop_quote_command_outcome"),
            ]},
        ),
    ]
