import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, close_old_connections, connections, transaction
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from .models import (
    GrantChange,
    MerchantGrant,
    MerchantMembership,
    MerchantPermission,
    MerchantRole,
    MerchantStore,
)
from .services import GrantConflict, InvalidGrant, change_staff_grant, require_grant


def synthetic_members():
    store = MerchantStore.objects.create(pk=1, name="Synthetic store")
    users = get_user_model().objects
    owner = MerchantMembership.objects.create(
        store=store, user=users.create_user(username="synthetic-owner"),
        role=MerchantRole.OWNER,
    )
    staff = MerchantMembership.objects.create(
        store=store, user=users.create_user(username="synthetic-staff"),
        role=MerchantRole.STAFF,
    )
    return owner, staff


class MerchantGrantTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner, cls.staff = synthetic_members()
        cls.outsider = get_user_model().objects.create_user(
            username="synthetic-outsider", is_staff=True, is_superuser=True,
        )

    def _change(self, **overrides):
        data = {
            "target_id": self.staff.pk,
            "permission": MerchantPermission.CATALOGUE_EDIT,
            "enabled": True,
            "expected_revision": 0,
            "operation_id": uuid.uuid4(),
        }
        data.update(overrides)
        return change_staff_grant(self.owner.user, **data)

    def test_membership_and_explicit_grants_required(self):
        for user in (self.owner.user, self.staff.user, self.outsider):
            with self.subTest(user=user.pk), self.assertRaises(PermissionDenied):
                require_grant(user, MerchantPermission.CATALOGUE_EDIT)
        self.client.force_login(self.staff.user)
        self.assertContains(self.client.get(reverse("merchant-entry")), "No explicit")
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(reverse("merchant-entry")).status_code, 403)
        self.assertEqual(self.client.get(reverse("merchant-roles")).status_code, 403)

    def test_owner_grant_revoke_and_audit(self):
        grant = self._change()
        self.assertEqual(grant.actor_id, self.owner.pk)
        self.assertEqual(grant.target_id, self.staff.pk)
        self.assertFalse(grant.enabled_before)
        self.assertTrue(grant.enabled_after)
        self.assertEqual(grant.result_revision, 1)
        self.assertEqual(
            require_grant(self.staff.user, MerchantPermission.CATALOGUE_EDIT).pk,
            self.staff.pk,
        )
        self.client.force_login(self.staff.user)
        self.assertContains(self.client.get(reverse("merchant-entry")), "Edit catalogue")
        revoke = self._change(enabled=False, expected_revision=1)
        self.assertTrue(revoke.enabled_before)
        self.assertFalse(revoke.enabled_after)
        self.assertEqual(revoke.result_revision, 2)
        with self.assertRaises(PermissionDenied):
            require_grant(self.staff.user, MerchantPermission.CATALOGUE_EDIT)
        self.assertNotContains(self.client.get(reverse("merchant-entry")), "Edit catalogue")
        self.staff.refresh_from_db()
        self.assertEqual(self.staff.revision, 2)
        self.assertEqual(MerchantGrant.objects.count(), 0)
        self.assertEqual(GrantChange.objects.count(), 2)

    def test_retry_and_conflicting_operation_id(self):
        key = uuid.uuid4()
        first = self._change(operation_id=key)
        second = self._change(operation_id=key)
        self.assertEqual(first.pk, second.pk)
        with self.assertRaises(GrantConflict):
            self._change(operation_id=key, enabled=False)
        self.staff.refresh_from_db()
        self.assertEqual(self.staff.revision, 1)
        self.assertEqual(MerchantGrant.objects.count(), 1)
        self.assertEqual(GrantChange.objects.count(), 1)

    def test_stale_revision_has_no_effect(self):
        self._change()
        with self.assertRaises(GrantConflict):
            self._change(permission=MerchantPermission.STOCK_ADJUST)
        self.assertEqual(MerchantGrant.objects.count(), 1)
        self.assertEqual(GrantChange.objects.count(), 1)

    def test_noop_is_audited_without_revision_change(self):
        event = self._change(enabled=False)
        self.assertFalse(event.enabled_before)
        self.assertFalse(event.enabled_after)
        self.assertEqual(event.result_revision, 0)
        self.staff.refresh_from_db()
        self.assertEqual(self.staff.revision, 0)
        self.assertEqual(MerchantGrant.objects.count(), 0)
        self.assertEqual(GrantChange.objects.count(), 1)

    def test_no_grant_for_out_of_scope_or_owner_target(self):
        for permission in ("refund", "customer.export", "roles.manage"):
            with self.subTest(permission=permission), self.assertRaises(InvalidGrant):
                self._change(permission=permission)
        with self.assertRaises(PermissionDenied):
            self._change(target_id=self.owner.pk)
        with self.assertRaises(PermissionDenied):
            self._change(target_id=self.staff.pk + 999)
        self.assertEqual(GrantChange.objects.count(), 0)

    def test_inactive_membership_removes_access(self):
        self._change()
        MerchantMembership.objects.filter(pk=self.staff.pk).update(active=False)
        with self.assertRaises(PermissionDenied):
            require_grant(self.staff.user, MerchantPermission.CATALOGUE_EDIT)
        with self.assertRaises(PermissionDenied):
            self._change(enabled=False, expected_revision=1)

    def test_staff_direct_role_requests_are_denied(self):
        self._change()
        self.client.force_login(self.staff.user)
        url = reverse("merchant-roles")
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, {
            "target_id": self.staff.pk,
            "permission": "stock.adjust",
            "action": "grant",
            "expected_revision": 1,
            "operation_id": uuid.uuid4(),
        }).status_code, 403)
        self.assertEqual(MerchantGrant.objects.count(), 1)
        self.assertEqual(GrantChange.objects.count(), 1)

    def test_out_of_phase_direct_refund_and_customer_export_are_unavailable(self):
        # P01 deliberately has no refund or customer export endpoints. These
        # are representative direct requests, not future approved API contracts.
        self._change()
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff.user)
        self.assertEqual(client.get(reverse("merchant-entry")).status_code, 200)
        token = client.cookies["csrftoken"].value
        for path in ("/merchant/orders/1/refund/", "/merchant/customers/export/"):
            with self.subTest(path=path):
                for response in (
                    client.get(path),
                    client.post(path, {"csrfmiddlewaretoken": token}),
                ):
                    self.assertEqual(response.status_code, 404)
                    self.assertNotIn("Content-Disposition", response.headers)
                    self.assertNotContains(response, "synthetic-owner", status_code=404)
        self.staff.refresh_from_db()
        self.assertEqual(self.staff.revision, 1)
        self.assertEqual(MerchantGrant.objects.count(), 1)
        self.assertEqual(GrantChange.objects.count(), 1)

    def test_owner_http_write_requires_csrf_and_checks_revision(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner.user)
        url = reverse("merchant-roles")
        page = client.get(url)
        self.assertContains(page, self.staff.user.username)
        data = {
            "target_id": self.staff.pk,
            "permission": "catalogue.edit",
            "action": "grant",
            "expected_revision": 0,
            "operation_id": uuid.uuid4(),
        }
        self.assertEqual(client.post(url, data).status_code, 403)
        self.assertEqual(GrantChange.objects.count(), 0)
        data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        self.assertRedirects(client.post(url, data), url)
        self.assertRedirects(client.post(url, data), url)
        self.assertEqual(client.post(url, {
            **data, "operation_id": uuid.uuid4(),
        }).status_code, 409)
        self.assertEqual(client.post(url, {
            **data, "permission": "customer.export",
        }).status_code, 400)
        self.assertEqual(GrantChange.objects.count(), 1)
        self.assertEqual(MerchantGrant.objects.count(), 1)
        self.assertContains(client.get(url), "Edit catalogue")

    def test_database_constraints(self):
        self._change()
        for operation in (
            lambda: MerchantStore.objects.create(pk=2, name="Unexpected store"),
            lambda: MerchantGrant.objects.create(
                membership=self.staff, permission=MerchantPermission.CATALOGUE_EDIT,
            ),
            lambda: MerchantGrant.objects.create(
                membership=self.staff, permission="roles.manage",
            ),
        ):
            with self.assertRaises(IntegrityError), transaction.atomic():
                operation()
        self.assertEqual(MerchantStore.objects.count(), 1)
        self.assertEqual(MerchantGrant.objects.count(), 1)


class MerchantGrantConcurrencyTests(TransactionTestCase):
    def test_two_competing_changes_only_one_commits(self):
        owner, staff = synthetic_members()
        owner_user_id, target_id = owner.user_id, staff.pk
        start = Barrier(2, timeout=10)

        def worker(permission):
            close_old_connections()
            try:
                user = get_user_model().objects.get(pk=owner_user_id)
                start.wait()
                try:
                    change_staff_grant(
                        user, target_id=target_id, permission=permission,
                        enabled=True, expected_revision=0, operation_id=uuid.uuid4(),
                    )
                except GrantConflict:
                    return "conflict"
                return "committed"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, [
                MerchantPermission.CATALOGUE_EDIT, MerchantPermission.STOCK_ADJUST,
            ]))
        self.assertCountEqual(results, ["committed", "conflict"])
        staff.refresh_from_db()
        self.assertEqual(staff.revision, 1)
        self.assertEqual(MerchantGrant.objects.count(), 1)
        self.assertEqual(GrantChange.objects.count(), 1)
