"""P03 exact synthetic PIN rules. No pickup, carrier calls, quote or order."""
import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from decimal import Decimal

from django.core.exceptions import PermissionDenied
from django.db import transaction

from accounts.models import MerchantRole, MerchantStore
from accounts.services import active_membership

from .models import (
    Category, DeliveryDecision, DeliveryRule, DeliveryRuleChange, DeliveryScope, Product, Variant,
)
from .public_reads import SYNTHETIC_STORE_ID, public_variants
from .services import CatalogueConflict, CatalogueInvalid, MAX_CATEGORY_DEPTH, MAX_REVISION

MAX_FEE = Decimal("999999.99")
MAX_ETA_DAYS = 365
PIN_PATTERN = re.compile(r"[0-9]{6}")


def normalize_pin(value):
    # Trim surrounding whitespace only; do not coerce integers, Unicode digits,
    # wildcard, ranges or partial matches into a PIN.
    if isinstance(value, str) and len(value) <= 32 and PIN_PATTERN.fullmatch(value.strip()):
        return value.strip()
    raise CatalogueInvalid("Enter exactly six PIN digits.")


def authorize_delivery(user, *, lock=False):
    actor = active_membership(user, lock=lock)
    if actor.role != MerchantRole.OWNER or actor.store_id != SYNTHETIC_STORE_ID:
        raise PermissionDenied
    return actor


def _terms(decision, fee, eta_days):
    if decision == DeliveryDecision.DENY:
        if fee is not None or eta_days is not None:
            raise CatalogueInvalid("Denied rules cannot specify a charge or ETA.")
        return None, None
    if decision != DeliveryDecision.ALLOW or (
        not isinstance(fee, Decimal) or not fee.is_finite()
        or not 0 <= fee <= MAX_FEE or fee.as_tuple().exponent < -2
        or type(eta_days) is not int or not 0 <= eta_days <= MAX_ETA_DAYS
    ):
        raise CatalogueInvalid("Allowed rules need a nonnegative synthetic INR charge and an ETA in days.")
    return fee.quantize(Decimal("0.01")), eta_days


def _snapshot(rule):
    return {
        "scope": rule.scope, "pin": rule.pin, "category_id": rule.category_id,
        "product_id": rule.product_id, "variant_id": rule.variant_id,
        "decision": rule.decision, "fee": format(rule.fee, ".2f") if rule.fee is not None else None,
        "eta_days": rule.eta_days, "revision": rule.revision,
    }


def _target(store_id, scope, reference):
    if scope == DeliveryScope.STORE:
        if reference:
            raise CatalogueInvalid("Store scope requires a blank target reference.")
        return {}
    model, field = {
        DeliveryScope.CATEGORY: (Category, "slug"),
        DeliveryScope.PRODUCT: (Product, "slug"),
        DeliveryScope.VARIANT: (Variant, "sku"),
    }[scope]
    targets = model.objects.filter(store_id=store_id, **{field: reference})
    if scope == DeliveryScope.VARIANT:
        targets = targets.filter(product__store_id=store_id)
    target_id = targets.values_list("pk", flat=True).first()
    if target_id is None:
        raise CatalogueInvalid("No matching target in this store.")
    return {f"{scope}_id": target_id}


@transaction.atomic
def save_delivery_rule(user, *, operation_id, expected_revision, decision, fee, eta_days, reason,
                       rule_id=None, scope=None, target_reference="", pin=None):
    """A create or versioned edit; replay identical committed input only.

    The server derives actor/store. Scope, target and PIN are immutable on
    edit, so an old rule cannot silently become a different policy key.
    Store lock serializes policy changes with accepted catalogue/tree writes.
    """
    actor = authorize_delivery(user, lock=True)
    if (
        not isinstance(operation_id, uuid.UUID) or type(expected_revision) is not int
        or not 0 <= expected_revision < MAX_REVISION
        or not isinstance(reason, str) or not reason.strip() or len(reason.strip()) > 240
        or any(ord(c) < 32 for c in reason.strip())
    ):
        raise CatalogueInvalid("A valid operation, revision and change reason are required.")
    reason = reason.strip()
    fee, eta_days = _terms(decision, fee, eta_days)
    if rule_id is None:
        if expected_revision != 0 or scope not in DeliveryScope.values or (
            not isinstance(target_reference, str) or len(target_reference) > 100
        ):
            raise CatalogueInvalid("Choose a valid rule scope and target.")
        target_reference = target_reference.strip()
        pin = normalize_pin(pin)
    elif (
        type(rule_id) is not int or rule_id <= 0 or expected_revision < 1
        or scope is not None or pin is not None or target_reference != ""
    ):
        raise CatalogueInvalid("Rule identity cannot be changed while editing.")
    canonical = {
        "rule_id": rule_id, "scope": scope, "target_reference": target_reference,
        "pin": pin, "expected_revision": expected_revision, "decision": decision,
        "fee": format(fee, ".2f") if fee is not None else None, "eta_days": eta_days, "reason": reason,
    }
    fingerprint = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    MerchantStore.objects.select_for_update().get(pk=actor.store_id)
    previous = DeliveryRuleChange.objects.filter(actor=actor, operation_id=operation_id).first()
    if previous is not None:
        if previous.request_hash != fingerprint or previous.rule.store_id != actor.store_id:
            raise CatalogueConflict("Operation identity already used with different input.")
        return previous
    rules = DeliveryRule.objects.filter(store_id=actor.store_id)
    if rule_id is None:
        target = _target(actor.store_id, scope, target_reference)
        if rules.filter(scope=scope, pin=pin, **target).exists():
            raise CatalogueConflict("This exact rule already exists. Edit the existing rule.")
        rule = DeliveryRule.objects.create(
            store_id=actor.store_id, scope=scope, pin=pin, decision=decision, fee=fee,
            eta_days=eta_days, **target,
        )
        before = None
    else:
        rule = rules.select_for_update().filter(pk=rule_id).first()
        if rule is None:
            raise PermissionDenied
        if rule.revision != expected_revision:
            raise CatalogueConflict("Delivery rule revision changed. Reload the rule.")
        before = _snapshot(rule)
        rule.decision, rule.fee, rule.eta_days = decision, fee, eta_days
        rule.revision += 1
        rule.save(update_fields=["decision", "fee", "eta_days", "revision"])
    return DeliveryRuleChange.objects.create(
        rule=rule, actor=actor, operation_id=operation_id, request_hash=fingerprint,
        expected_revision=expected_revision, result_revision=rule.revision,
        before=before, after=_snapshot(rule), reason=reason,
    )


@dataclass(frozen=True)
class DeliveryResult:
    eligible: bool
    code: str
    fee: Decimal | None = None
    eta_days: int | None = None
    rule_id: int | None = None
    rule_revision: int | None = None
    scope: str | None = None


def _rule_result(rule):
    if rule.decision == DeliveryDecision.DENY:
        return DeliveryResult(False, "explicit_deny", rule_id=rule.pk,
                              rule_revision=rule.revision, scope=rule.scope)
    try:
        fee, eta = _terms(rule.decision, rule.fee, rule.eta_days)
    except CatalogueInvalid:
        return DeliveryResult(False, "invalid_policy")
    return DeliveryResult(True, "allowed", fee, eta, rule.pk, rule.revision, rule.scope)


def _category_path(category_id, store_id):
    seen = []
    while category_id is not None:
        if category_id in seen or len(seen) >= MAX_CATEGORY_DEPTH:
            raise CatalogueInvalid("Invalid category path.")
        row = Category.objects.filter(pk=category_id, store_id=store_id).values("parent_id").first()
        if row is None:
            raise CatalogueInvalid("Invalid category path.")
        seen.append(category_id)
        category_id = row["parent_id"]
    return seen


@transaction.atomic
def evaluate_delivery(variant_id, pin, *, method="delivery"):
    """Evaluate current published SKU under the restricted fixture convention.

    Future cart/quote commands must invoke the same evaluator and revalidate
    under the owning transaction. Multiple applicable category rules are
    ambiguous (even if their terms agree): fail closed rather than choose an
    unapproved ancestor priority. No method other than delivery is enabled.
    """
    if method != "delivery":
        return DeliveryResult(False, "method_unavailable")
    try:
        pin = normalize_pin(pin)
    except CatalogueInvalid:
        return DeliveryResult(False, "invalid_pin")
    if type(variant_id) is not int or variant_id <= 0 or variant_id > 9223372036854775807:
        return DeliveryResult(False, "variant_unavailable")
    # The accepted catalogue locks store before writes. Standalone reads use
    # the same lock to avoid mixing policy/tree/SKU revisions across queries.
    if not MerchantStore.objects.select_for_update().filter(pk=SYNTHETIC_STORE_ID).first():
        return DeliveryResult(False, "variant_unavailable")
    variant = public_variants().select_related("product").filter(pk=variant_id).first()
    if variant is None:
        return DeliveryResult(False, "variant_unavailable")
    rules = DeliveryRule.objects.filter(store_id=SYNTHETIC_STORE_ID, pin=pin)
    for level, target in (
        (DeliveryScope.VARIANT, {"variant_id": variant.pk}),
        (DeliveryScope.PRODUCT, {"product_id": variant.product_id}),
    ):
        rule = rules.filter(scope=level, **target).first()
        if rule is not None:
            return _rule_result(rule)
    try:
        categories = _category_path(variant.product.category_id, SYNTHETIC_STORE_ID)
    except CatalogueInvalid:
        return DeliveryResult(False, "invalid_policy")
    matching = list(rules.filter(scope=DeliveryScope.CATEGORY, category_id__in=categories)[:2])
    if len(matching) > 1:
        return DeliveryResult(False, "ambiguous_category")
    if matching:
        return _rule_result(matching[0])
    rule = rules.filter(scope=DeliveryScope.STORE).first()
    return _rule_result(rule) if rule is not None else DeliveryResult(False, "no_rule")
