import django.db.models.deletion
from django.db import migrations, models
from django.db.models import F, Q


class Migration(migrations.Migration):
    dependencies = [("catalogue", "0003_staged_import")]

    operations = [
        migrations.AddField(
            model_name="variant", name="on_hand",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="variant", name="stock_revision",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddConstraint(
            model_name="variant",
            constraint=models.CheckConstraint(condition=Q(on_hand__gte=0, on_hand__lte=1000000), name="variant_stock_bounds"),
        ),
        migrations.CreateModel(
            name="StockLedger",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("operation_id", models.UUIDField()),
                ("kind", models.CharField(choices=[("adjustment", "Manual adjustment"), ("import_opening", "CSV opening stock")], max_length=16)),
                ("delta", models.IntegerField()),
                ("reason", models.CharField(max_length=240)),
                ("quantity_before", models.PositiveIntegerField()),
                ("quantity_after", models.PositiveIntegerField()),
                ("expected_revision", models.PositiveIntegerField()),
                ("result_revision", models.PositiveIntegerField()),
                ("recorded_at", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantmembership")),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantstore")),
                ("variant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="stock_ledger", to="catalogue.variant")),
                ("import_row", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="catalogue.importrow")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["actor", "operation_id"], name="stock_unique_operation"),
                models.UniqueConstraint(fields=["variant", "result_revision"], name="stock_unique_revision"),
                models.CheckConstraint(
                    condition=Q(quantity_before__gte=0, quantity_before__lte=1000000,
                                quantity_after__gte=0, quantity_after__lte=1000000,
                                delta__gte=-1000000, delta__lte=1000000)
                    & ~Q(delta=0) & Q(quantity_after=F("quantity_before") + F("delta")),
                    name="stock_quantity_consistent",
                ),
                models.CheckConstraint(condition=Q(result_revision=F("expected_revision") + 1), name="stock_revision_consistent"),
                models.CheckConstraint(condition=~Q(reason=""), name="stock_reason_required"),
                models.CheckConstraint(
                    condition=Q(kind="adjustment", import_row__isnull=True)
                    | Q(kind="import_opening", import_row__isnull=False, delta__gt=0,
                        quantity_before=0, expected_revision=0),
                    name="stock_source_consistent",
                ),
            ]},
        ),
    ]
