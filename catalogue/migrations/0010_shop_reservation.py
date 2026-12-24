import uuid

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import F, Q


class Migration(migrations.Migration):
    dependencies = [("catalogue", "0009_shop_quote")]
    operations = [
        migrations.AddField(
            model_name="variant", name="reserved", field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddConstraint(
            model_name="variant",
            constraint=models.CheckConstraint(condition=Q(reserved__gte=0, reserved__lte=F("on_hand")), name="variant_reserved_bounds"),
        ),
        migrations.CreateModel(
            name="ShopReservation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("cart", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalogue.shopcart")),
                ("quote", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, to="catalogue.shopquote")),
                ("reference", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("state", models.CharField(choices=[("active", "Active"), ("released", "Released"), ("expired", "Expired")], default="active", max_length=10)),
                ("revision", models.PositiveIntegerField(default=1)),
                ("created_at", models.DateTimeField()),
                ("expires_at", models.DateTimeField()),
                ("ended_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={"indexes": [models.Index(fields=["state", "expires_at"], name="shop_reservation_due_idx")],
                "constraints": [
                    models.UniqueConstraint(fields=["cart"], condition=Q(state="active"), name="shop_reservation_one_active"),
                    models.CheckConstraint(condition=Q(expires_at__gt=F("created_at")), name="shop_reservation_expiry"),
                    models.CheckConstraint(condition=Q(state="active", revision=1, ended_at__isnull=True)
                        | Q(state="released", revision=2, ended_at__isnull=False, ended_at__gte=F("created_at"), ended_at__lt=F("expires_at"))
                        | Q(state="expired", revision=2, ended_at__isnull=False, ended_at__gte=F("expires_at")),
                        name="shop_reservation_state_shape"),
                ]},
        ),
        migrations.CreateModel(
            name="ShopReservationLine",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("reservation", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalogue.shopreservation")),
                ("variant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalogue.variant")),
                ("quantity", models.PositiveSmallIntegerField()),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["reservation", "variant"], name="shop_reservation_variant_once"),
                models.CheckConstraint(condition=Q(quantity__gte=1, quantity__lte=99), name="shop_reservation_quantity"),
            ]},
        ),
        migrations.CreateModel(
            name="ReservationMovement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("line", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalogue.shopreservationline")),
                ("revision", models.PositiveSmallIntegerField()),
                ("delta", models.IntegerField()),
                ("reserved_before", models.PositiveIntegerField()),
                ("reserved_after", models.PositiveIntegerField()),
                ("recorded_at", models.DateTimeField()),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["line", "revision"], name="shop_reservation_movement_once"),
                models.CheckConstraint(condition=Q(revision=1, delta__gte=1, delta__lte=99)
                    | Q(revision=2, delta__gte=-99, delta__lte=-1), name="shop_reservation_movement_kind"),
                models.CheckConstraint(condition=Q(reserved_after=F("reserved_before") + F("delta"))
                    & Q(reserved_before__lte=1000000, reserved_after__lte=1000000), name="shop_reservation_movement_math"),
            ]},
        ),
        migrations.CreateModel(
            name="ShopReservationCommand",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("cart", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalogue.shopcart")),
                ("operation_id", models.UUIDField()),
                ("request_hash", models.CharField(max_length=64)),
                ("reservation", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalogue.shopreservation")),
                ("outcome", models.CharField(max_length=10)),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["cart", "operation_id"], name="shop_reservation_command_once"),
                models.CheckConstraint(condition=Q(outcome__in=["held", "released", "expired"]), name="shop_reservation_command_outcome"),
            ]},
        ),
    ]
