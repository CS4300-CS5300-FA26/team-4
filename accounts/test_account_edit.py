"""Unit and integration tests for User Story D-11 (Edit Account Details)."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AccountEditViewsTest(TestCase):
    """Verify authenticated account editing flows for D-11."""

    def setUp(self):
        self.password = "OriginalPass123!"
        self.user = User.objects.create_user(
            username="d11user",
            email="original@example.com",
            password=self.password,
        )
        self.other_user = User.objects.create_user(
            username="otheruser",
            email="taken@example.com",
            password=self.password,
        )

    def test_anonymous_users_are_redirected_to_login(self):
        """All D-11 edit endpoints require authentication."""
        for url_name in (
            "edit_account",
            "edit_email",
            "edit_profile_picture",
            "edit_password",
        ):
            response = self.client.get(reverse(url_name))
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse("login"), response.url)

    def test_edit_account_hub_lists_editable_options(self):
        """Edit Account Details hub renders links for email, picture, and password."""
        self.client.force_login(self.user)
        response = self.client.get(reverse("edit_account"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("edit_email"))
        self.assertContains(response, reverse("edit_profile_picture"))
        self.assertContains(response, reverse("edit_password"))

    def test_edit_email_updates_user_email(self):
        """Submitting a valid unique email saves it and redirects to account settings."""
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("edit_email"),
            {"email": "updated@example.com"},
        )
        self.assertRedirects(response, reverse("edit_account"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "updated@example.com")

    def test_edit_email_rejects_duplicate_email(self):
        """Submitting another user's email fails validation without saving."""
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("edit_email"),
            {"email": "taken@example.com"},
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "original@example.com")

    def test_edit_password_updates_hash_and_keeps_session(self):
        """Valid password change updates hash and preserves active login session."""
        self.client.force_login(self.user)
        new_pass = "NewSecurePass456!"
        response = self.client.post(
            reverse("edit_password"),
            {
                "old_password": self.password,
                "new_password1": new_pass,
                "new_password2": new_pass,
            },
            follow=True,
        )
        self.assertRedirects(response, reverse("edit_account"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_pass))
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_edit_password_rejects_wrong_old_password(self):
        """Invalid current password leaves existing password unchanged."""
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("edit_password"),
            {
                "old_password": "WrongPassword!",
                "new_password1": "NewSecurePass456!",
                "new_password2": "NewSecurePass456!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))

        def test_current_email_is_only_shown_on_email_edit_page(self):
            self.client.force_login(self.user)

            settings_page = self.client.get(reverse("edit_account"))
            self.assertEqual(settings_page.status_code, 200)
            self.assertNotContains(settings_page, self.user.email)

            email_page = self.client.get(reverse("edit_email"))
            self.assertContains(
                email_page,
                f"<p><strong>Current email</strong> {self.user.email}</p>",
                html=True,
            )