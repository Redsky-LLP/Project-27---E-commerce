import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalogue", "0002_pricing_publication_media")]

    operations = [
        migrations.CreateModel(
            name="ImportBatch",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("preview_key", models.UUIDField()),
                ("file_sha256", models.CharField(max_length=64)),
                ("mapping_version", models.CharField(max_length=40)),
                ("fingerprint", models.CharField(max_length=64)),
                ("state", models.CharField(choices=[("staged", "Staged"), ("validated", "Validated"), ("committed", "Committed"), ("rejected", "Rejected")], default="staged", max_length=12)),
                ("revision", models.PositiveIntegerField(default=1)),
                ("commit_key", models.UUIDField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("finalized_at", models.DateTimeField(blank=True, null=True)),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantmembership")),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.merchantstore")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["actor", "preview_key"], name="import_unique_preview"),
                models.UniqueConstraint(fields=["actor", "commit_key"], name="import_unique_commit"),
                models.CheckConstraint(
                    condition=models.Q(state__in=["staged", "validated", "committed", "rejected"]),
                    name="import_valid_batch_state",
                ),
                models.CheckConstraint(
                    condition=models.Q(commit_key__isnull=True, finalized_at__isnull=True, revision=1)
                    | models.Q(commit_key__isnull=False, finalized_at__isnull=False, revision=2, state__in=["committed", "rejected"]),
                    name="import_finalization_consistent",
                ),
                models.CheckConstraint(
                    condition=~models.Q(state="committed") | models.Q(commit_key__isnull=False),
                    name="import_committed_has_identity",
                ),
            ]},
        ),
        migrations.CreateModel(
            name="ImportRow",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("row_number", models.PositiveIntegerField()),
                ("sku", models.CharField(blank=True, max_length=64)),
                ("payload", models.JSONField(default=dict)),
                ("errors", models.JSONField(default=list)),
                ("preview_eligible", models.BooleanField(default=False)),
                ("state", models.CharField(choices=[("ready", "Ready"), ("rejected", "Rejected"), ("committed", "Committed"), ("conflict", "Conflict at commit")], max_length=12)),
                ("requested_quantity", models.PositiveIntegerField(blank=True, null=True)),
                ("committed_quantity", models.PositiveIntegerField(default=0)),
                ("batch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="rows", to="catalogue.importbatch")),
                ("variant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="catalogue.variant")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=["batch", "row_number"], name="import_unique_row"),
                models.CheckConstraint(
                    condition=models.Q(state__in=["ready", "rejected", "committed", "conflict"]),
                    name="import_valid_row_state",
                ),
                models.CheckConstraint(
                    condition=models.Q(state="committed", variant__isnull=False, preview_eligible=True,
                                       requested_quantity__isnull=False, committed_quantity=models.F("requested_quantity"))
                    | (~models.Q(state="committed") & models.Q(variant__isnull=True, committed_quantity=0)),
                    name="import_row_commit_consistent",
                ),
            ]},
        ),
    ]
