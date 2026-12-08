"""Unit and integration tests for User Story D-11."""

import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import (
    TestCase,
    override_settings,
)
from django.urls import reverse

from .models import Profile


User = get_user_model()


class AccountEditViewsTest(TestCase):
    """Verify authenticated account editing flows for D-11."""

    def setUp(self):
        self.password = (
            "OriginalPass123!"
        )

        self.user = (
            User.objects.create_user(
                username="d11user",
                email="original@example.com",
                password=self.password,
            )
        )

        self.other_user = (
            User.objects.create_user(
                username="otheruser",
                email="taken@example.com",
                password=self.password,
            )
        )

    def test_anonymous_users_are_redirected_to_login(self):
        """All D-11 edit endpoints require authentication."""

        for url_name in (
            "edit_account",
            "edit_email",
            "edit_profile_picture",
            "edit_password",
        ):
            response = self.client.get(
                reverse(
                    url_name
                )
            )

            self.assertEqual(
                response.status_code,
                302,
            )

            self.assertIn(
                reverse(
                    "login"
                ),
                response.url,
            )

    def test_edit_account_hub_lists_editable_options(self):
        """Account hub shows email, picture, and password options."""

        self.client.force_login(
            self.user
        )

        response = self.client.get(
            reverse(
                "edit_account"
            )
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            reverse(
                "edit_email"
            ),
        )

        self.assertContains(
            response,
            reverse(
                "edit_profile_picture"
            ),
        )

        self.assertContains(
            response,
            reverse(
                "edit_password"
            ),
        )

    def test_edit_email_updates_user_email(self):
        """A valid unique email is saved."""

        self.client.force_login(
            self.user
        )

        response = self.client.post(
            reverse(
                "edit_email"
            ),
            {
                "email":
                    "updated@example.com"
            },
        )

        self.assertRedirects(
            response,
            reverse(
                "edit_account"
            ),
        )

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.email,
            "updated@example.com",
        )

    def test_edit_email_rejects_duplicate_email(self):
        """Another user's email cannot be reused."""

        self.client.force_login(
            self.user
        )

        response = self.client.post(
            reverse(
                "edit_email"
            ),
            {
                "email":
                    "taken@example.com"
            },
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.email,
            "original@example.com",
        )

    def test_edit_password_updates_hash_and_keeps_session(self):
        """Password changes without logging the user out."""

        self.client.force_login(
            self.user
        )

        new_pass = (
            "NewSecurePass456!"
        )

        response = self.client.post(
            reverse(
                "edit_password"
            ),
            {
                "old_password":
                    self.password,
                "new_password1":
                    new_pass,
                "new_password2":
                    new_pass,
            },
            follow=True,
        )

        self.assertRedirects(
            response,
            reverse(
                "edit_account"
            ),
        )

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password(
                new_pass
            )
        )

        self.assertTrue(
            response
            .wsgi_request
            .user
            .is_authenticated
        )

    def test_edit_password_rejects_wrong_old_password(self):
        """Wrong current password leaves the password unchanged."""

        self.client.force_login(
            self.user
        )

        response = self.client.post(
            reverse(
                "edit_password"
            ),
            {
                "old_password":
                    "WrongPassword!",
                "new_password1":
                    "NewSecurePass456!",
                "new_password2":
                    "NewSecurePass456!",
            },
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password(
                self.password
            )
        )


class ProfilePictureTest(TestCase):
    """Verify profile-picture persistence for D-11."""

    def setUp(self):
        self.media_directory = (
            tempfile.TemporaryDirectory()
        )

        self.media_override = (
            override_settings(
                MEDIA_ROOT=(
                    self.media_directory.name
                )
            )
        )

        self.media_override.enable()

        self.user = (
            User.objects.create_user(
                username="pictureuser",
                password="TestPass123!",
            )
        )

        self.client.force_login(
            self.user
        )

    def tearDown(self):
        self.media_override.disable()

        self.media_directory.cleanup()

    def test_profile_is_created_when_page_is_opened(self):
        """Opening the page creates a profile for the user."""

        response = self.client.get(
            reverse(
                "edit_profile_picture"
            )
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertTrue(
            Profile.objects.filter(
                user=self.user
            ).exists()
        )

    def test_profile_picture_is_saved(self):
        """Uploaded profile picture persists on the profile."""

        upload = (
            SimpleUploadedFile(
                "profile.png",
                b"fake image data",
                content_type="image/png",
            )
        )

        response = self.client.post(
            reverse(
                "edit_profile_picture"
            ),
            {
                "profile_picture":
                    upload,
            },
        )

        self.assertRedirects(
            response,
            reverse(
                "edit_account"
            ),
        )

        profile = (
            Profile.objects.get(
                user=self.user
            )
        )

        self.assertTrue(
            profile
            .profile_picture
            .name
            .endswith(
                "profile.png"
            )
        )

    def test_profile_picture_rejects_invalid_extension(self):
        """Non-image file extensions fail validation."""

        upload = (
            SimpleUploadedFile(
                "profile.txt",
                b"not an image",
                content_type="text/plain",
            )
        )

        response = self.client.post(
            reverse(
                "edit_profile_picture"
            ),
            {
                "profile_picture":
                    upload,
            },
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        profile = (
            Profile.objects.get(
                user=self.user
            )
        )

        self.assertFalse(
            profile.profile_picture
        )