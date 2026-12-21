from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


PERMISSIONS = [
    ("catalogue.view", "View catalogue"),
    ("catalogue.edit", "Edit catalogue"),
    ("catalogue.price", "Edit price"),
    ("catalogue.publish", "Publish catalogue"),
    ("catalogue.import", "Import catalogue"),
    ("stock.view", "View stock"),
    ("stock.adjust", "Adjust stock"),
    ("category.manage", "Manage categories"),
]


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.CreateModel(
            name="MerchantStore",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120)),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(condition=models.Q(id=1), name="merchant_single_store"),
                ],
            },
        ),
        migrations.CreateModel(
            name="MerchantMembership",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("role", models.CharField(choices=[("owner", "Owner"), ("staff", "Staff")], max_length=10)),
                ("active", models.BooleanField(default=True)),
                ("revision", models.PositiveIntegerField(default=0)),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantstore")),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(condition=models.Q(role__in=["owner", "staff"]), name="merchant_valid_role"),
                ],
            },
        ),
        migrations.CreateModel(
            name="MerchantGrant",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("permission", models.CharField(choices=PERMISSIONS, max_length=32)),
                ("granted_at", models.DateTimeField(auto_now_add=True)),
                ("membership", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="grants", to="accounts.merchantmembership")),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=["membership", "permission"], name="merchant_unique_grant"),
                    models.CheckConstraint(condition=models.Q(permission__in=[p for p, _ in PERMISSIONS]), name="merchant_valid_permission"),
                ],
            },
        ),
        migrations.CreateModel(
            name="GrantChange",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("operation_id", models.UUIDField()),
                ("permission", models.CharField(choices=PERMISSIONS, max_length=32)),
                ("expected_revision", models.PositiveIntegerField()),
                ("result_revision", models.PositiveIntegerField()),
                ("enabled_before", models.BooleanField()),
                ("enabled_after", models.BooleanField()),
                ("recorded_at", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="grant_actions", to="accounts.merchantmembership")),
                ("target", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="grant_history", to="accounts.merchantmembership")),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=["actor", "operation_id"], name="merchant_unique_grant_operation"),
                    models.CheckConstraint(condition=models.Q(permission__in=[p for p, _ in PERMISSIONS]), name="merchant_valid_audit_permission"),
                ],
            },
        ),
    ]
