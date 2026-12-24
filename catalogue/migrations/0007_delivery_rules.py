from decimal import Decimal

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import F, Q


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial"), ("catalogue", "0006_public_discoverability")]

    operations = [
        migrations.CreateModel(
            name="DeliveryRule",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("store", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='accounts.merchantstore')),
                ("scope", models.CharField(max_length=8, choices=[('store', 'Store'), ('category', 'Category'), ('product', 'Product'), ('variant', 'Variant')])),
                ("category", models.ForeignKey(null=True, blank=True, on_delete=django.db.models.deletion.PROTECT, to='catalogue.category')),
                ("product", models.ForeignKey(null=True, blank=True, on_delete=django.db.models.deletion.PROTECT, to='catalogue.product')),
                ("variant", models.ForeignKey(null=True, blank=True, on_delete=django.db.models.deletion.PROTECT, to='catalogue.variant')),
                ("pin", models.CharField(max_length=6)),
                ("decision", models.CharField(max_length=5, choices=[('allow', 'Allow'), ('deny', 'Deny')])),
                ("fee", models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)),
                ("eta_days", models.PositiveSmallIntegerField(null=True, blank=True)),
                ("revision", models.PositiveIntegerField(default=1)),
            ],
            options={"constraints": [
                models.CheckConstraint(condition=Q(scope='store', category__isnull=True, product__isnull=True, variant__isnull=True) | Q(scope='category', category__isnull=False, product__isnull=True, variant__isnull=True) | Q(scope='product', category__isnull=True, product__isnull=False, variant__isnull=True) | Q(scope='variant', category__isnull=True, product__isnull=True, variant__isnull=False), name='delivery_rule_scope_target'),
                models.CheckConstraint(condition=Q(pin__regex='^[0-9]{6}$'), name='delivery_rule_exact_pin'),
                models.CheckConstraint(condition=Q(decision='deny', fee__isnull=True, eta_days__isnull=True) | Q(decision='allow', fee__isnull=False, fee__gte=0, fee__lte=Decimal('999999.99'), eta_days__isnull=False, eta_days__gte=0, eta_days__lte=365), name='delivery_rule_terms'),
                models.CheckConstraint(condition=Q(revision__gte=1, revision__lte=2147483647), name='delivery_rule_revision'),
                models.UniqueConstraint(fields=['store', 'pin'], condition=Q(scope='store'), name='delivery_rule_store_pin'),
                models.UniqueConstraint(fields=['store', 'category', 'pin'], condition=Q(scope='category'), name='delivery_rule_category_pin'),
                models.UniqueConstraint(fields=['store', 'product', 'pin'], condition=Q(scope='product'), name='delivery_rule_product_pin'),
                models.UniqueConstraint(fields=['store', 'variant', 'pin'], condition=Q(scope='variant'), name='delivery_rule_variant_pin'),
            ]},
        ),
        migrations.CreateModel(
            name="DeliveryRuleChange",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("rule", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='catalogue.deliveryrule')),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='accounts.merchantmembership')),
                ("operation_id", models.UUIDField()),
                ("request_hash", models.CharField(max_length=64)),
                ("expected_revision", models.PositiveIntegerField()),
                ("result_revision", models.PositiveIntegerField()),
                ("before", models.JSONField(null=True)),
                ("after", models.JSONField()),
                ("reason", models.CharField(max_length=240)),
                ("recorded_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=['actor', 'operation_id'], name='delivery_change_operation'),
                models.UniqueConstraint(fields=['rule', 'result_revision'], name='delivery_change_revision_once'),
                models.CheckConstraint(condition=Q(result_revision=F('expected_revision') + 1), name='delivery_change_revision'),
            ]},
        ),
    ]
