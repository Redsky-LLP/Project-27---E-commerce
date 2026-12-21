from secrets import token_urlsafe

from django.contrib.auth import SESSION_KEY, get_user_model
from django.test import Client, TestCase
from django.urls import reverse


class MerchantAuthenticationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.test_password = token_urlsafe(32)
        users = get_user_model().objects
        cls.user = users.create_user(
            username="synthetic-catalogue-user",
            password=cls.test_password,
        )
        cls.inactive = users.create_user(
            username="synthetic-inactive-user",
            password=cls.test_password,
            is_active=False,
        )

    def _csrf_client(self):
        client = Client(enforce_csrf_checks=True)
        response = client.get(reverse("merchant-login"))
        self.assertEqual(response.status_code, 200)
        return client

    def _post_login(self, client, username, password, **extra):
        return client.post(
            reverse("merchant-login"),
            {
                "username": username,
                "password": password,
                "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
                **extra,
            },
        )

    def test_anonymous_merchant_entry_redirects_to_login(self):
        self.assertRedirects(
            self.client.get(reverse("merchant-entry")),
            reverse("merchant-login") + "?next=" + reverse("merchant-entry"),
            fetch_redirect_response=False,
        )

    def test_authentication_alone_does_not_grant_merchant_access(self):
        client = self._csrf_client()
        response = self._post_login(
            client, self.user.username, self.test_password,
        )
        self.assertRedirects(
            response, reverse("merchant-entry"), fetch_redirect_response=False,
        )
        self.assertEqual(client.session[SESSION_KEY], str(self.user.pk))
        denied = client.get(reverse("merchant-entry"))
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.content, b"Merchant access is not granted.")

    def test_invalid_and_inactive_credentials_do_not_create_session(self):
        for username, password in (
            (self.user.username, token_urlsafe(32)),
            ("synthetic-unknown-user", self.test_password),
            (self.inactive.username, self.test_password),
        ):
            with self.subTest(username=username):
                client = self._csrf_client()
                response = self._post_login(client, username, password)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
                self.assertNotIn(SESSION_KEY, client.session)

    def test_login_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            reverse("merchant-login"),
            {"username": self.user.username, "password": self.test_password},
        )
        self.assertEqual(response.status_code, 403)
        self.assertNotIn(SESSION_KEY, client.session)

    def test_login_rejects_external_redirect(self):
        client = self._csrf_client()
        response = self._post_login(
            client, self.user.username, self.test_password,
            next="https://outside.example.invalid/",
        )
        self.assertRedirects(
            response, reverse("merchant-entry"), fetch_redirect_response=False,
        )

    def test_logout_requires_post_and_csrf(self):
        client = self._csrf_client()
        self._post_login(client, self.user.username, self.test_password)
        self.assertIn(SESSION_KEY, client.session)
        self.assertEqual(client.get(reverse("merchant-logout")).status_code, 405)
        self.assertEqual(client.post(reverse("merchant-logout")).status_code, 403)
        self.assertIn(SESSION_KEY, client.session)
        response = client.post(
            reverse("merchant-logout"),
            {"csrfmiddlewaretoken": client.cookies["csrftoken"].value},
        )
        self.assertRedirects(
            response, reverse("merchant-login"), fetch_redirect_response=False,
        )
        self.assertNotIn(SESSION_KEY, client.session)

    def test_authenticated_merchant_entry_rejects_write(self):
        client = self._csrf_client()
        self._post_login(client, self.user.username, self.test_password)
        response = client.post(
            reverse("merchant-entry"),
            {"csrfmiddlewaretoken": client.cookies["csrftoken"].value},
        )
        self.assertEqual(response.status_code, 405)
