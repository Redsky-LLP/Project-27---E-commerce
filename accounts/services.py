"""Store-scoped authorization. No Django admin or superuser bypass."""
import uuid

from django.core.exceptions import PermissionDenied
from django.db import transaction

from .models import (
    GrantChange,
    MerchantGrant,
    MerchantMembership,
    MerchantPermission,
    MerchantRole,
)


class GrantConflict(Exception):
    """Stale revision or an operation identifier reused with different input."""


class InvalidGrant(ValueError):
    """Invalid input to the supported P01 grant operation."""


def active_membership(user, *, lock=False):
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied
    memberships = MerchantMembership.objects.filter(
        user_id=user.pk, user__is_active=True, active=True,
    )
    if lock:
        # The caller must be in an atomic transaction. Keep this membership
        # locked through the protected mutation to serialize against revocation.
        memberships = memberships.select_for_update(of=("self",))
    membership = memberships.first()
    if membership is None:
        raise PermissionDenied
    return membership


def require_grant(user, permission, *, lock=False):
    if permission not in MerchantPermission.values:
        raise PermissionDenied
    member = active_membership(user, lock=lock)
    if not member.grants.filter(permission=permission).exists():
        raise PermissionDenied
    return member


def require_owner(user):
    member = active_membership(user)
    if member.role != MerchantRole.OWNER:
        raise PermissionDenied
    return member


@transaction.atomic
def change_staff_grant(
    user, *, target_id, permission, enabled, expected_revision, operation_id,
):
    """Grant or revoke exactly one P01 capability and audit the committed outcome.

    Identical retries from the same actor return the original audit record.
    Neither a stale version nor a conflicting retry can change the target.
    """
    actor = require_owner(user)
    if (
        permission not in MerchantPermission.values
        or type(enabled) is not bool
        or type(expected_revision) is not int
        or not 0 <= expected_revision <= 2147483647
        or type(target_id) is not int
        or target_id <= 0
        or not isinstance(operation_id, uuid.UUID)
    ):
        raise InvalidGrant

    # Lock in stable ID order, narrowed by the actor's server-derived store.
    # Recheck authority under the lock; clients cannot supply a store or actor.
    locked = {
        member.pk: member
        for member in MerchantMembership.objects.select_for_update(of=("self",))
        .select_related("user")
        .filter(store_id=actor.store_id, pk__in=[actor.pk, target_id])
        .order_by("pk")
    }
    actor = locked.get(actor.pk)
    target = locked.get(target_id)
    if (
        actor is None or not actor.active or not actor.user.is_active
        or actor.role != MerchantRole.OWNER
        or target is None or not target.active or not target.user.is_active
        or target.role != MerchantRole.STAFF
    ):
        raise PermissionDenied

    previous = GrantChange.objects.filter(
        actor=actor, operation_id=operation_id,
    ).first()
    if previous is not None:
        if (
            previous.target_id != target_id
            or previous.permission != permission
            or previous.expected_revision != expected_revision
            or previous.enabled_after != enabled
        ):
            raise GrantConflict
        return previous

    if target.revision != expected_revision:
        raise GrantConflict

    current = MerchantGrant.objects.filter(membership=target, permission=permission)
    before = current.exists()
    if before != enabled:
        if enabled:
            MerchantGrant.objects.create(membership=target, permission=permission)
        else:
            current.delete()
        target.revision += 1
        target.save(update_fields=["revision"])

    return GrantChange.objects.create(
        actor=actor, target=target, operation_id=operation_id,
        permission=permission, expected_revision=expected_revision,
        result_revision=target.revision, enabled_before=before, enabled_after=enabled,
    )
