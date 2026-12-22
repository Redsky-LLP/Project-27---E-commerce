import uuid

from django.db import models
from django.db.models import F, Q


class Category(models.Model):
    store = models.ForeignKey("accounts.MerchantStore", on_delete=models.PROTECT)
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=100)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="children",
    )
    seo_title = models.CharField(max_length=160, blank=True, default="")
    seo_description = models.CharField(max_length=160, blank=True, default="")
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["store", "slug"], name="cat_unique_slug"),
            models.CheckConstraint(condition=~Q(id=F("parent_id")), name="cat_no_self_parent"),
        ]

    def __str__(self):
        return self.name


class Collection(models.Model):
    store = models.ForeignKey("accounts.MerchantStore", on_delete=models.PROTECT)
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=100)
    # Optional classification, not a dependency on the category's position.
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.PROTECT)
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["store", "slug"], name="coll_unique_slug"),
        ]

    def __str__(self):
        return self.name


class AttributeKind(models.TextChoices):
    TEXT = "text", "Text"
    INTEGER = "integer", "Integer"
    DECIMAL = "decimal", "Decimal"
    BOOLEAN = "boolean", "Boolean"


class AttributeDefinition(models.Model):
    store = models.ForeignKey("accounts.MerchantStore", on_delete=models.PROTECT)
    code = models.SlugField(max_length=48)
    label = models.CharField(max_length=120)
    kind = models.CharField(max_length=12, choices=AttributeKind.choices)
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["store", "code"], name="attr_unique_code"),
            models.CheckConstraint(condition=Q(kind__in=AttributeKind.values), name="attr_valid_kind"),
        ]


class ProductState(models.TextChoices):
    DRAFT = "draft", "Draft"
    PUBLISHED = "published", "Published"
    ARCHIVED = "archived", "Archived"


class Product(models.Model):
    store = models.ForeignKey("accounts.MerchantStore", on_delete=models.PROTECT)
    title = models.CharField(max_length=160)
    slug = models.SlugField(max_length=100)
    description = models.TextField(max_length=2000, blank=True)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.PROTECT)
    collections = models.ManyToManyField(Collection, blank=True, related_name="products")
    attributes = models.JSONField(default=dict, blank=True)
    state = models.CharField(max_length=12, choices=ProductState.choices, default=ProductState.DRAFT)
    seo_title = models.CharField(max_length=160, blank=True, default="")
    seo_description = models.CharField(max_length=160, blank=True, default="")
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["store", "slug"], name="product_unique_slug"),
            models.CheckConstraint(condition=Q(state__in=ProductState.values), name="product_valid_state"),
        ]

    def __str__(self):
        return self.title


class PublicSlugAlias(models.Model):
    """Former, reviewed synthetic public slug; a stable FK, never a target URL."""
    store = models.ForeignKey("accounts.MerchantStore", on_delete=models.PROTECT)
    namespace = models.CharField(max_length=8, choices=[("product", "Product"), ("category", "Category")])
    slug = models.SlugField(max_length=100)
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.PROTECT,
                                related_name="public_aliases")
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.PROTECT,
                                 related_name="public_aliases")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["store", "namespace", "slug"], name="public_alias_unique_slug"),
            models.CheckConstraint(
                condition=Q(namespace="product", product__isnull=False, category__isnull=True)
                | Q(namespace="category", category__isnull=False, product__isnull=True),
                name="public_alias_valid_target",
            ),
        ]


class Variant(models.Model):
    store = models.ForeignKey("accounts.MerchantStore", on_delete=models.PROTECT)
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="variants")
    sku = models.CharField(max_length=64)
    label = models.CharField(max_length=120)
    attributes = models.JSONField(default=dict, blank=True)
    sellable = models.BooleanField(default=False)
    # Fixed-point INR inputs; a proposed sale needs an explicit P02 time window.
    currency = models.CharField(max_length=3, default="INR")
    regular_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    sale_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    sale_starts_at = models.DateTimeField(null=True, blank=True)
    sale_ends_at = models.DateTimeField(null=True, blank=True)
    price_revision = models.PositiveIntegerField(default=0)
    # P01 has no holds: on-hand is also available; all mutations use the ledger service.
    on_hand = models.PositiveIntegerField(default=0)
    stock_revision = models.PositiveIntegerField(default=0)
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["store", "sku"], name="variant_unique_sku"),
            models.CheckConstraint(condition=Q(on_hand__gte=0, on_hand__lte=1000000), name="variant_stock_bounds"),
            models.CheckConstraint(
                condition=Q(sku__regex=r"^[A-Z0-9][A-Z0-9._-]{0,63}$"),
                name="variant_normalized_sku",
            ),
            models.CheckConstraint(condition=Q(currency="INR"), name="variant_currency_inr"),
            models.CheckConstraint(
                condition=Q(regular_price__isnull=True) | Q(regular_price__gt=0),
                name="variant_regular_price_valid",
            ),
            models.CheckConstraint(
                condition=Q(sale_price__isnull=True) | (
                    Q(regular_price__isnull=False, sale_price__gt=0)
                    & Q(sale_price__lt=F("regular_price"))
                ),
                name="variant_sale_price_valid",
            ),
            models.CheckConstraint(
                condition=Q(sellable=False) | Q(
                    regular_price__isnull=False, regular_price__gt=0, price_revision__gt=0,
                ),
                name="variant_sellable_priced",
            ),
            models.CheckConstraint(
                condition=Q(sale_starts_at__isnull=True, sale_ends_at__isnull=True) | Q(
                    sale_starts_at__isnull=False, sale_ends_at__isnull=False,
                    sale_ends_at__gt=F("sale_starts_at"), sale_price__isnull=False,
                    sale_price__gt=0, regular_price__isnull=False, regular_price__gt=0,
                    sale_price__lt=F("regular_price"), price_revision__gt=0,
                ),
                name="variant_valid_sale_window",
            ),
        ]


class MediaStatus(models.TextChoices):
    READY = "ready", "Ready"
    RETIRED = "retired", "Retired"


class SyntheticMediaKey(models.TextChoices):
    CHAIR = "chair.png", "Synthetic chair illustration"
    SHIRT = "shirt.png", "Synthetic shirt illustration"


class ProductMedia(models.Model):
    store = models.ForeignKey("accounts.MerchantStore", on_delete=models.PROTECT)
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="media")
    storage_key = models.CharField(max_length=64, choices=SyntheticMediaKey.choices)
    media_type = models.CharField(max_length=20, default="image/png")
    alt_text = models.CharField(max_length=180)
    status = models.CharField(max_length=10, choices=MediaStatus.choices, default=MediaStatus.READY)
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["product", "storage_key"], name="media_unique_product_key"),
            models.CheckConstraint(
                condition=Q(storage_key__in=SyntheticMediaKey.values), name="media_synthetic_key",
            ),
            models.CheckConstraint(condition=Q(media_type="image/png"), name="media_png_only"),
            models.CheckConstraint(condition=Q(status__in=MediaStatus.values), name="media_valid_status"),
        ]


class CatalogueChange(models.Model):
    store = models.ForeignKey("accounts.MerchantStore", on_delete=models.PROTECT)
    actor = models.ForeignKey("accounts.MerchantMembership", on_delete=models.PROTECT)
    operation_id = models.UUIDField()
    action = models.CharField(max_length=40)
    fingerprint = models.CharField(max_length=64)
    target_id = models.PositiveBigIntegerField()
    expected_revision = models.PositiveIntegerField()
    result_revision = models.PositiveIntegerField()
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    reason = models.CharField(max_length=240, blank=True, default="")
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["actor", "operation_id"], name="cat_unique_operation"),
        ]



class ImportBatchState(models.TextChoices):
    STAGED = "staged", "Staged"
    VALIDATED = "validated", "Validated"
    COMMITTED = "committed", "Committed"
    REJECTED = "rejected", "Rejected"


class ImportRowState(models.TextChoices):
    READY = "ready", "Ready"
    REJECTED = "rejected", "Rejected"
    COMMITTED = "committed", "Committed"
    CONFLICT = "conflict", "Conflict at commit"


class ImportBatch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store = models.ForeignKey("accounts.MerchantStore", on_delete=models.PROTECT)
    actor = models.ForeignKey("accounts.MerchantMembership", on_delete=models.PROTECT)
    preview_key = models.UUIDField()
    file_sha256 = models.CharField(max_length=64)
    mapping_version = models.CharField(max_length=40)
    fingerprint = models.CharField(max_length=64)
    state = models.CharField(max_length=12, choices=ImportBatchState.choices, default=ImportBatchState.STAGED)
    revision = models.PositiveIntegerField(default=1)
    commit_key = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finalized_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["actor", "preview_key"], name="import_unique_preview"),
            models.UniqueConstraint(fields=["actor", "commit_key"], name="import_unique_commit"),
            models.CheckConstraint(condition=Q(state__in=ImportBatchState.values), name="import_valid_batch_state"),
            models.CheckConstraint(
                condition=Q(commit_key__isnull=True, finalized_at__isnull=True, revision=1)
                | Q(commit_key__isnull=False, finalized_at__isnull=False, revision=2, state__in=["committed", "rejected"]),
                name="import_finalization_consistent",
            ),
            models.CheckConstraint(
                condition=~Q(state="committed") | Q(commit_key__isnull=False),
                name="import_committed_has_identity",
            ),
        ]


class ImportRow(models.Model):
    batch = models.ForeignKey(ImportBatch, on_delete=models.PROTECT, related_name="rows")
    row_number = models.PositiveIntegerField()
    sku = models.CharField(max_length=64, blank=True)
    payload = models.JSONField(default=dict)
    errors = models.JSONField(default=list)
    preview_eligible = models.BooleanField(default=False)
    state = models.CharField(max_length=12, choices=ImportRowState.choices)
    requested_quantity = models.PositiveIntegerField(null=True, blank=True)
    committed_quantity = models.PositiveIntegerField(default=0)
    variant = models.ForeignKey(Variant, null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["batch", "row_number"], name="import_unique_row"),
            models.CheckConstraint(condition=Q(state__in=ImportRowState.values), name="import_valid_row_state"),
            models.CheckConstraint(
                condition=Q(state="committed", variant__isnull=False, preview_eligible=True,
                            requested_quantity__isnull=False, committed_quantity=F("requested_quantity"))
                | (~Q(state="committed") & Q(variant__isnull=True, committed_quantity=0)),
                name="import_row_commit_consistent",
            ),
        ]


class StockKind(models.TextChoices):
    ADJUSTMENT = "adjustment", "Manual adjustment"
    IMPORT_OPENING = "import_opening", "CSV opening stock"


class StockLedger(models.Model):
    store = models.ForeignKey("accounts.MerchantStore", on_delete=models.PROTECT)
    actor = models.ForeignKey("accounts.MerchantMembership", on_delete=models.PROTECT)
    variant = models.ForeignKey(Variant, on_delete=models.PROTECT, related_name="stock_ledger")
    operation_id = models.UUIDField()
    kind = models.CharField(max_length=16, choices=StockKind.choices)
    import_row = models.OneToOneField(ImportRow, null=True, blank=True, on_delete=models.PROTECT)
    delta = models.IntegerField()
    reason = models.CharField(max_length=240)
    quantity_before = models.PositiveIntegerField()
    quantity_after = models.PositiveIntegerField()
    expected_revision = models.PositiveIntegerField()
    result_revision = models.PositiveIntegerField()
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["actor", "operation_id"], name="stock_unique_operation"),
            models.UniqueConstraint(fields=["variant", "result_revision"], name="stock_unique_revision"),
            models.CheckConstraint(
                condition=Q(quantity_before__gte=0, quantity_before__lte=1000000,
                            quantity_after__gte=0, quantity_after__lte=1000000,
                            delta__gte=-1000000, delta__lte=1000000)
                & ~Q(delta=0) & Q(quantity_after=F("quantity_before") + F("delta")),
                name="stock_quantity_consistent",
            ),
            models.CheckConstraint(
                condition=Q(result_revision=F("expected_revision") + 1),
                name="stock_revision_consistent",
            ),
            models.CheckConstraint(condition=~Q(reason=""), name="stock_reason_required"),
            models.CheckConstraint(
                condition=Q(kind="adjustment", import_row__isnull=True)
                | Q(kind="import_opening", import_row__isnull=False, delta__gt=0,
                    quantity_before=0, expected_revision=0),
                name="stock_source_consistent",
            ),
        ]
