import uuid
from decimal import Decimal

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
    # Physical stock stays ledger-backed; P03 holds change only reserved.
    on_hand = models.PositiveIntegerField(default=0)
    reserved = models.PositiveIntegerField(default=0)
    stock_revision = models.PositiveIntegerField(default=0)
    revision = models.PositiveIntegerField(default=1)

    @property
    def available_quantity(self):
        return self.on_hand - self.reserved

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["store", "sku"], name="variant_unique_sku"),
            models.CheckConstraint(condition=Q(reserved__gte=0, reserved__lte=F("on_hand")), name="variant_reserved_bounds"),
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


class DeliveryScope(models.TextChoices):
    STORE = "store", "Store"
    CATEGORY = "category", "Category"
    PRODUCT = "product", "Product"
    VARIANT = "variant", "Variant"


class DeliveryDecision(models.TextChoices):
    ALLOW = "allow", "Allow"
    DENY = "deny", "Deny"


class DeliveryRule(models.Model):
    """One exact PIN rule for one delivery scope; synthetic delivery only."""
    store = models.ForeignKey("accounts.MerchantStore", on_delete=models.PROTECT)
    scope = models.CharField(max_length=8, choices=DeliveryScope.choices)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.PROTECT)
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.PROTECT)
    variant = models.ForeignKey(Variant, null=True, blank=True, on_delete=models.PROTECT)
    pin = models.CharField(max_length=6)
    decision = models.CharField(max_length=5, choices=DeliveryDecision.choices)
    fee = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    eta_days = models.PositiveSmallIntegerField(null=True, blank=True)
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(scope="store", category__isnull=True, product__isnull=True, variant__isnull=True)
                | Q(scope="category", category__isnull=False, product__isnull=True, variant__isnull=True)
                | Q(scope="product", category__isnull=True, product__isnull=False, variant__isnull=True)
                | Q(scope="variant", category__isnull=True, product__isnull=True, variant__isnull=False),
                name="delivery_rule_scope_target",
            ),
            models.CheckConstraint(condition=Q(pin__regex=r"^[0-9]{6}$"), name="delivery_rule_exact_pin"),
            models.CheckConstraint(
                condition=Q(decision="deny", fee__isnull=True, eta_days__isnull=True)
                | Q(decision="allow", fee__isnull=False, fee__gte=0, fee__lte=Decimal("999999.99"),
                    eta_days__isnull=False, eta_days__gte=0, eta_days__lte=365),
                name="delivery_rule_terms",
            ),
            models.CheckConstraint(condition=Q(revision__gte=1, revision__lte=2147483647),
                                   name="delivery_rule_revision"),
            models.UniqueConstraint(fields=["store", "pin"], condition=Q(scope="store"),
                                    name="delivery_rule_store_pin"),
            models.UniqueConstraint(fields=["store", "category", "pin"], condition=Q(scope="category"),
                                    name="delivery_rule_category_pin"),
            models.UniqueConstraint(fields=["store", "product", "pin"], condition=Q(scope="product"),
                                    name="delivery_rule_product_pin"),
            models.UniqueConstraint(fields=["store", "variant", "pin"], condition=Q(scope="variant"),
                                    name="delivery_rule_variant_pin"),
        ]


class DeliveryRuleChange(models.Model):
    """Immutable-by-service operational readback and replay binding."""
    rule = models.ForeignKey(DeliveryRule, on_delete=models.PROTECT)
    actor = models.ForeignKey("accounts.MerchantMembership", on_delete=models.PROTECT)
    operation_id = models.UUIDField()
    request_hash = models.CharField(max_length=64)
    expected_revision = models.PositiveIntegerField()
    result_revision = models.PositiveIntegerField()
    before = models.JSONField(null=True)
    after = models.JSONField()
    reason = models.CharField(max_length=240)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["actor", "operation_id"], name="delivery_change_operation"),
            models.UniqueConstraint(fields=["rule", "result_revision"], name="delivery_change_revision_once"),
            models.CheckConstraint(condition=Q(result_revision=F("expected_revision") + 1),
                                   name="delivery_change_revision"),
        ]


class ShopCart(models.Model):
    """Synthetic cart owned by an authenticated-to-session server binding."""
    store = models.ForeignKey("accounts.MerchantStore", on_delete=models.PROTECT)
    session_binding = models.CharField(max_length=64)
    revision = models.PositiveIntegerField(default=0)
    pin = models.CharField(max_length=6, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["store", "session_binding"], name="shop_cart_session_once"),
            models.CheckConstraint(condition=Q(session_binding__regex="^[0-9a-f]{64}$"), name="shop_cart_binding_shape"),
            models.CheckConstraint(condition=Q(pin="") | Q(pin__regex="^[0-9]{6}$"), name="shop_cart_pin_shape"),
        ]


class ShopCartLine(models.Model):
    cart = models.ForeignKey(ShopCart, on_delete=models.CASCADE)
    variant = models.ForeignKey(Variant, on_delete=models.PROTECT)
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    quantity = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["cart", "variant"], name="shop_cart_variant_once"),
            models.CheckConstraint(condition=Q(quantity__gte=1, quantity__lte=99), name="shop_cart_quantity_bounds"),
        ]


class ShopCartChange(models.Model):
    cart = models.ForeignKey(ShopCart, on_delete=models.CASCADE)
    operation_id = models.UUIDField()
    request_hash = models.CharField(max_length=64)
    expected_revision = models.PositiveIntegerField()
    result_revision = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["cart", "operation_id"], name="shop_cart_operation_once"),
            models.UniqueConstraint(fields=["cart", "result_revision"], name="shop_cart_revision_once"),
            models.CheckConstraint(condition=Q(result_revision=F("expected_revision") + 1), name="shop_cart_change_revision"),
        ]


class ShopQuote(models.Model):
    """Versioned synthetic server quote. Only confirmation time may be updated."""
    cart = models.ForeignKey(ShopCart, on_delete=models.PROTECT)
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    version = models.PositiveIntegerField()
    cart_revision = models.PositiveIntegerField()
    basis_hash = models.CharField(max_length=64)
    policy_version = models.CharField(max_length=40)
    currency = models.CharField(max_length=3, default="INR")
    lines = models.JSONField()
    regular_subtotal = models.DecimalField(max_digits=18, decimal_places=2)
    discount = models.DecimalField(max_digits=18, decimal_places=2)
    subtotal = models.DecimalField(max_digits=18, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=18, decimal_places=2)
    additional_tax = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total = models.DecimalField(max_digits=18, decimal_places=2)
    eta_days = models.PositiveSmallIntegerField()
    issued_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["cart", "version"], name="shop_quote_version_once"),
            models.CheckConstraint(condition=Q(version__gte=1, cart_revision__gte=1), name="shop_quote_version_positive"),
            models.CheckConstraint(condition=Q(currency="INR", regular_subtotal__gt=0,
                discount__gte=0, subtotal__gt=0, delivery_fee__gte=0, additional_tax=0, total__gt=0,
                eta_days__lte=365), name="shop_quote_component_bounds"),
            models.CheckConstraint(condition=Q(subtotal=F("regular_subtotal") - F("discount"),
                total=F("subtotal") + F("delivery_fee") + F("additional_tax")), name="shop_quote_arithmetic"),
            models.CheckConstraint(condition=Q(expires_at__gt=F("issued_at")), name="shop_quote_expiry"),
            models.CheckConstraint(condition=Q(confirmed_at__isnull=True) | Q(
                confirmed_at__gte=F("issued_at"), confirmed_at__lt=F("expires_at")), name="shop_quote_confirm_time"),
        ]


class ShopQuoteCommand(models.Model):
    """Request-bound issue/confirm receipt; replay returns its original outcome."""
    cart = models.ForeignKey(ShopCart, on_delete=models.PROTECT)
    operation_id = models.UUIDField()
    request_hash = models.CharField(max_length=64)
    quote = models.ForeignKey(ShopQuote, on_delete=models.PROTECT)
    outcome = models.CharField(max_length=12)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["cart", "operation_id"], name="shop_quote_command_once"),
            models.CheckConstraint(condition=Q(outcome__in=["issued", "confirmed", "requote"]), name="shop_quote_command_outcome"),
        ]


class ShopReservation(models.Model):
    """A single synthetic hold for a confirmed, exact quote version."""
    cart = models.ForeignKey(ShopCart, on_delete=models.PROTECT)
    quote = models.OneToOneField(ShopQuote, on_delete=models.PROTECT)
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    state = models.CharField(max_length=10, default="active",
                             choices=[("active", "Active"), ("released", "Released"), ("expired", "Expired")])
    revision = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["state", "expires_at"], name="shop_reservation_due_idx")]
        constraints = [
            models.UniqueConstraint(fields=["cart"], condition=Q(state="active"), name="shop_reservation_one_active"),
            models.CheckConstraint(condition=Q(expires_at__gt=F("created_at")), name="shop_reservation_expiry"),
            models.CheckConstraint(condition=Q(state="active", revision=1, ended_at__isnull=True)
                | Q(state="released", revision=2, ended_at__isnull=False, ended_at__gte=F("created_at"), ended_at__lt=F("expires_at"))
                | Q(state="expired", revision=2, ended_at__isnull=False, ended_at__gte=F("expires_at")),
                name="shop_reservation_state_shape"),
        ]


class ShopReservationLine(models.Model):
    reservation = models.ForeignKey(ShopReservation, on_delete=models.PROTECT)
    variant = models.ForeignKey(Variant, on_delete=models.PROTECT)
    quantity = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["reservation", "variant"], name="shop_reservation_variant_once"),
            models.CheckConstraint(condition=Q(quantity__gte=1, quantity__lte=99), name="shop_reservation_quantity"),
        ]


class ReservationMovement(models.Model):
    """Append-only by service: commitment movement, not physical stock."""
    line = models.ForeignKey(ShopReservationLine, on_delete=models.PROTECT)
    revision = models.PositiveSmallIntegerField()
    delta = models.IntegerField()
    reserved_before = models.PositiveIntegerField()
    reserved_after = models.PositiveIntegerField()
    recorded_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["line", "revision"], name="shop_reservation_movement_once"),
            models.CheckConstraint(condition=Q(revision=1, delta__gte=1, delta__lte=99)
                | Q(revision=2, delta__gte=-99, delta__lte=-1), name="shop_reservation_movement_kind"),
            models.CheckConstraint(condition=Q(reserved_after=F("reserved_before") + F("delta"))
                & Q(reserved_before__lte=1000000, reserved_after__lte=1000000), name="shop_reservation_movement_math"),
        ]


class ShopReservationCommand(models.Model):
    cart = models.ForeignKey(ShopCart, on_delete=models.PROTECT)
    operation_id = models.UUIDField()
    request_hash = models.CharField(max_length=64)
    reservation = models.ForeignKey(ShopReservation, on_delete=models.PROTECT)
    outcome = models.CharField(max_length=10)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["cart", "operation_id"], name="shop_reservation_command_once"),
            models.CheckConstraint(condition=Q(outcome__in=["held", "released", "expired"]), name="shop_reservation_command_outcome"),
        ]
