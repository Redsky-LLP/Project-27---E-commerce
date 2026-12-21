from django.conf import settings
from django.db import models


class MerchantRole(models.TextChoices):
    OWNER = "owner", "Owner"
    STAFF = "staff", "Staff"


# P01 command vocabulary only. These are not default grants or live policy.
class MerchantPermission(models.TextChoices):
    CATALOGUE_VIEW = "catalogue.view", "View catalogue"
    CATALOGUE_EDIT = "catalogue.edit", "Edit catalogue"
    CATALOGUE_PRICE = "catalogue.price", "Edit price"
    CATALOGUE_PUBLISH = "catalogue.publish", "Publish catalogue"
    CATALOGUE_IMPORT = "catalogue.import", "Import catalogue"
    STOCK_VIEW = "stock.view", "View stock"
    STOCK_ADJUST = "stock.adjust", "Adjust stock"
    CATEGORY_MANAGE = "category.manage", "Manage categories"


class MerchantStore(models.Model):
    name = models.CharField(max_length=120)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="merchant_single_store"),
        ]


class MerchantMembership(models.Model):
    store = models.ForeignKey(MerchantStore, on_delete=models.PROTECT)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    role = models.CharField(max_length=10, choices=MerchantRole.choices)
    active = models.BooleanField(default=True)
    revision = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(role__in=MerchantRole.values),
                name="merchant_valid_role",
            ),
        ]


class MerchantGrant(models.Model):
    membership = models.ForeignKey(
        MerchantMembership, on_delete=models.PROTECT, related_name="grants",
    )
    permission = models.CharField(max_length=32, choices=MerchantPermission.choices)
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["membership", "permission"], name="merchant_unique_grant",
            ),
            models.CheckConstraint(
                condition=models.Q(permission__in=MerchantPermission.values),
                name="merchant_valid_permission",
            ),
        ]


class GrantChange(models.Model):
    actor = models.ForeignKey(
        MerchantMembership, on_delete=models.PROTECT, related_name="grant_actions",
    )
    target = models.ForeignKey(
        MerchantMembership, on_delete=models.PROTECT, related_name="grant_history",
    )
    operation_id = models.UUIDField()
    permission = models.CharField(max_length=32, choices=MerchantPermission.choices)
    expected_revision = models.PositiveIntegerField()
    result_revision = models.PositiveIntegerField()
    enabled_before = models.BooleanField()
    enabled_after = models.BooleanField()
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["actor", "operation_id"], name="merchant_unique_grant_operation",
            ),
            models.CheckConstraint(
                condition=models.Q(permission__in=MerchantPermission.values),
                name="merchant_valid_audit_permission",
            ),
        ]
