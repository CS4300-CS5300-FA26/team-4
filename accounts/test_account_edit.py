"""Unit and integration tests for User Story D-11."""

import tempfile
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import Profile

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
        """Edit Account Details hub renders links for"
        "email, picture, and password."""

        self.client.force_login(self.user)
        response = self.client.get(reverse("edit_account"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("edit_email"))
        self.assertContains(response, reverse("edit_profile_picture"))
        self.assertContains(response, reverse("edit_password"))

    def test_edit_email_updates_user_email(self):
        """Submitting a valid unique email saves it and redirects."""
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("edit_email"),
            {"email": "updated@example.com"},
        )

        self.assertRedirects(response, reverse("edit_account"))

        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "updated@example.com")
        profile_page = self.client.get(reverse("home"))

        self.assertContains(
            profile_page,
            '<span id="profile-email">updated@example.com</span>',
            html=True,
        )
        self.assertNotContains(profile_page, "original@example.com")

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
        """Valid password change updates hash and preserves login session."""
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
        """Current email is shown on the email page, not the account hub."""
        self.client.force_login(self.user)

        settings_page = self.client.get(reverse("edit_account"))
        self.assertEqual(settings_page.status_code, 200)
        self.assertNotContains(settings_page, self.user.email)

        email_page = self.client.get(reverse("edit_email"))
        self.assertContains(
            email_page,
            f"<p><strong>Current email:</strong> {self.user.email}</p>",
            html=True,
        )


class ProfilePictureTest(TestCase):
    """Verify profile-picture persistence for D-11."""

    def setUp(self):
        self.media_directory = tempfile.TemporaryDirectory()
        self.media_override = override_settings(
            MEDIA_ROOT=self.media_directory.name
        )
        self.media_override.enable()

        self.user = User.objects.create_user(
            username="pictureuser",
            password="TestPass123!",
        )
        self.client.force_login(self.user)

    def tearDown(self):
        self.media_override.disable()
        self.media_directory.cleanup()

    def test_profile_is_created_when_page_is_opened(self):
        """Opening the page creates a profile for the user."""
        response = self.client.get(reverse("edit_profile_picture"))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            Profile.objects.filter(user=self.user).exists()
        )

    def test_profile_picture_is_saved(self):
        """Uploaded profile picture persists on the profile."""
        valid_gif = (
            b"GIF89a\x01\x00\x01\x00\x80\x00\x00"
            b"\x00\x00\x00\xff\xff\xff!\xf9\x04\x01"
            b"\x00\x00\x00\x00,\x00\x00\x00\x00\x01"
            b"\x00\x01\x00\x00\x02\x02D\x01\x00;"
        )

        upload = SimpleUploadedFile(
            "profile.gif",
            valid_gif,
            content_type="image/gif",
        )

        response = self.client.post(
            reverse("edit_profile_picture"),
            {"profile_picture": upload},
        )

        self.assertRedirects(response, reverse("edit_account"))

        profile = Profile.objects.get(user=self.user)
        self.assertTrue(
            profile.profile_picture.name.endswith("profile.gif")
        )

        profile_page = self.client.get(reverse("home"))

        self.assertContains(
            profile_page,
            (
                '<img id="profile-picture" '
                f'src="{reverse("profile_picture")}" '
                'alt="Your profile picture" width="120">'
            ),
            html=True,
        )

        picture_response = self.client.get(reverse("profile_picture"))

        try:
            self.assertEqual(picture_response.status_code, 200)
            self.assertEqual(
                picture_response["Content-Type"],
                "image/gif",
            )
            self.assertEqual(
                b"".join(picture_response.streaming_content),
                valid_gif,
            )
        finally:
            picture_response.close()

    def test_profile_picture_rejects_invalid_extension(self):
        """Non-image file extensions fail validation."""
        upload = SimpleUploadedFile(
            "profile.txt",
            b"not an image",
            content_type="text/plain",
        )

        response = self.client.post(
            reverse("edit_profile_picture"),
            {"profile_picture": upload},
        )

        self.assertEqual(response.status_code, 200)

        profile = Profile.objects.get(user=self.user)
        self.assertFalse(profile.profile_picture)

    def test_profile_picture_rejects_fake_image(self):
        upload = SimpleUploadedFile(
            "profile.png",
            b"this is not actually a png",
            content_type="image/png",
        )

        response = self.client.post(
            reverse("edit_profile_picture"),
            {"profile_picture": upload},
        )

        self.assertEqual(response.status_code, 200)

        profile = Profile.objects.get(user=self.user)
        self.assertFalse(profile.profile_picture)

    def test_profile_picture_rejects_large_file(self):
        upload = SimpleUploadedFile(
            "profile.png",
            b"\x89PNG\r\n\x1a\n" + b"x" * (5 * 1024 * 1024),
            content_type="image/png",
        )

        response = self.client.post(
            reverse("edit_profile_picture"),
            {"profile_picture": upload},
        )

        self.assertEqual(response.status_code, 200)

        profile = Profile.objects.get(user=self.user)
        self.assertFalse(profile.profile_picture)

    def test_profile_picture_rejects_large_dimensions(self):
        image_file = BytesIO()
        Image.new("RGB", (4097, 1)).save(image_file, format="PNG")

        upload = SimpleUploadedFile(
            "wide.png",
            image_file.getvalue(),
            content_type="image/png",
        )

        response = self.client.post(
            reverse("edit_profile_picture"),
            {"profile_picture": upload},
        )

        self.assertEqual(response.status_code, 200)

        profile = Profile.objects.get(user=self.user)
        self.assertFalse(profile.profile_picture)

    def test_replacing_profile_picture_deletes_old_file(self):
        valid_gif = (
            b"GIF89a\x01\x00\x01\x00\x80\x00\x00"
            b"\x00\x00\x00\xff\xff\xff!\xf9\x04\x01"
            b"\x00\x00\x00\x00,\x00\x00\x00\x00\x01"
            b"\x00\x01\x00\x00\x02\x02D\x01\x00;"
        )

        first_upload = SimpleUploadedFile(
            "first.gif",
            valid_gif,
            content_type="image/gif",
        )

        self.client.post(
            reverse("edit_profile_picture"),
            {"profile_picture": first_upload},
        )

        profile = Profile.objects.get(user=self.user)
        old_name = profile.profile_picture.name
        storage = profile.profile_picture.storage

        self.assertTrue(storage.exists(old_name))

        second_upload = SimpleUploadedFile(
            "second.gif",
            valid_gif,
            content_type="image/gif",
        )

        response = self.client.post(
            reverse("edit_profile_picture"),
            {"profile_picture": second_upload},
        )

        self.assertRedirects(response, reverse("edit_account"))

        profile.refresh_from_db()

        self.assertFalse(storage.exists(old_name))
        self.assertTrue(
            storage.exists(profile.profile_picture.name)
        )
