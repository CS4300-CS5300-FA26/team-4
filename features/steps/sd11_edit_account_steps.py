from behave import given, when, then
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from io import BytesIO
from PIL import Image
import uuid
from accounts.models import Profile


@given("I have an account")
def step_have_account(context):
    unique_id = uuid.uuid4().hex[:8]

    context.user = User.objects.create_user(
        username=f"sd11user_{unique_id}",
        email=f"sd11user_{unique_id}@example.com",
        password="OldPassword123!"
    )

    def cleanup_account():
        profile = Profile.objects.filter(
            user=context.user
        ).first()

        if profile and profile.profile_picture:
            profile.profile_picture.delete(save=False)

        context.user.delete()

    context.add_cleanup(cleanup_account)

# --- View available account details to edit ---


@when("I click edit account details")
def step_click_edit_account(context):
    context.response = context.test.client.get(
        reverse("edit_account")  # check later
    )


@then("I should see a list of details I can change")
def step_see_edit_options(context):
    context.test.assertEqual(context.response.status_code, 200)


@then("the list should include email, profile picture, and password")
def step_see_account_fields(context):
    for field in ["email", "profile picture", "password"]:
        context.test.assertContains(context.response, field)

# --- Edit and save email ---


@when("I click edit email")
def step_click_edit_email(context):
    context.response = context.test.client.get(
        reverse("edit_email")  # check later
    )


@then("I should see a place to enter a new email")
def step_see_email_form(context):
    context.test.assertEqual(context.response.status_code, 200)
    context.test.assertContains(context.response, 'name="email"')


@when("I enter a new email address")
def step_enter_new_email(context):
    context.new_email = f"updated_{uuid.uuid4().hex[:8]}@example.com"


@when("I save my email changes")
def step_save_email(context):
    context.response = context.test.client.post(
        reverse("edit_email"),  # check later
        {"email": context.new_email}
    )

# --- Edit and save profile picture ---


@then("I should see my updated email on my profile")
def step_verify_updated_email(context):
    context.user.refresh_from_db()

    context.test.assertEqual(
        context.user.email,
        context.new_email,
    )

    context.response = context.test.client.get(reverse("home"))

    context.test.assertEqual(
        context.response.status_code,
        200,
    )

    context.test.assertContains(
        context.response,
        context.new_email,
    )


@when("I click edit profile picture")
def step_click_edit_picture(context):
    context.response = context.test.client.get(
        reverse("edit_profile_picture")  # check later
    )


@then("I should see a place to upload a new profile picture")
def step_see_picture_form(context):
    context.test.assertEqual(context.response.status_code, 200)
    context.test.assertContains(context.response, 'type="file"')


@when("I upload a new profile picture")
def step_upload_picture(context):
    image_buffer = BytesIO()

    image = Image.new("RGB", (10, 10), color="blue")
    image.save(image_buffer, format="PNG")
    image_buffer.seek(0)

    context.uploaded_picture = SimpleUploadedFile(
        "test_profile.png",
        image_buffer.getvalue(),
        content_type="image/png",
    )


@when("I save my profile picture changes")
def step_save_picture(context):
    context.response = context.test.client.post(
        reverse("edit_profile_picture"),
        {"profile_picture": context.uploaded_picture},
    )


@then("I should see my updated profile picture on my profile")
def step_verify_picture(context):
    context.user.profile.refresh_from_db()

    context.test.assertTrue(
        context.user.profile.profile_picture
    )

    context.test.assertTrue(
        context.user.profile.profile_picture.name.endswith(".png")
    )

    context.test.assertRedirects(
        context.response,
        reverse("edit_account"),
    )

    # Visit the actual profile page.
    context.response = context.test.client.get(reverse("home"))

    context.test.assertEqual(
        context.response.status_code,
        200,
    )

    context.test.assertContains(
        context.response,
        'id="profile-picture"',
    )
    picture_url = reverse("profile_picture")

    context.test.assertContains(
        context.response,
        f'src="{picture_url}"',
    )

    picture_response = context.test.client.get(picture_url)

    context.test.assertEqual(
        picture_response.status_code,
        200,
    )

    context.test.assertEqual(
        picture_response["Content-Type"],
        "image/png",
    )

# --- Edit and save password ---


@when("I click edit password")
def step_click_edit_password(context):
    context.response = context.test.client.get(
        reverse("edit_password")  # check later
    )


@then("I should see a place to enter a new password")
def step_see_password_form(context):
    context.test.assertEqual(context.response.status_code, 200)
    context.test.assertContains(context.response, 'name="new_password1"')


@when("I enter a new password")
def step_enter_new_password(context):
    context.new_password = "NewSecurePassword456!"


@when("I save my password changes")
def step_save_password(context):
    context.response = context.test.client.post(
        reverse("edit_password"),  # check later
        {
            "old_password": "OldPassword123!",
            "new_password1": context.new_password,
            "new_password2": context.new_password,
        }
    )


@then("my new password should work")
def step_verify_new_password(context):
    context.test.client.logout()

    login_successful = context.test.client.login(
        username=context.user.username,
        password=context.new_password,
    )

    context.test.assertTrue(
        login_successful,
        "The new password should allow the user to log in.",
    )


@then("my old password should no longer work")
def step_verify_old_password(context):
    context.test.client.logout()

    login_successful = context.test.client.login(
        username=context.user.username,
        password="OldPassword123!",
    )

    context.test.assertFalse(
        login_successful,
        "The old password should no longer allow the user to log in.",
    )

# --- Unauthenticated users cannot view account edit pages ---


@when("I log out")
def step_log_out(context):
    context.test.client.logout()


@then(
    "I should be redirected when I try to view or submit account changes"
)
def step_check_unauthenticated_access(context):
    # Save the original account information.
    context.user.refresh_from_db()
    profile, created = Profile.objects.get_or_create(
        user=context.user
    )
    profile.refresh_from_db()

    original_email = context.user.email
    original_picture = (
        profile.profile_picture.name
        if profile.profile_picture
        else ""
    )

    # Test viewing account-edit pages without logging in.
    get_routes = [
        "edit_account",
        "edit_email",
        "edit_profile_picture",
        "edit_password",
    ]

    for route in get_routes:
        response = context.test.client.get(reverse(route))

        context.test.assertEqual(
            response.status_code,
            302,
            f"{route} should require login when viewed.",
        )

    # Create a valid image for the unauthorized upload attempt.
    image_buffer = BytesIO()
    image = Image.new("RGB", (10, 10), color="blue")
    image.save(image_buffer, format="PNG")
    image_buffer.seek(0)

    uploaded_picture = SimpleUploadedFile(
        "unauthorized_test.png",
        image_buffer.getvalue(),
        content_type="image/png",
    )

    # Test submitting account changes without logging in.
    post_routes = [
        (
            "edit_email",
            {"email": "new@example.com"},
        ),
        (
            "edit_profile_picture",
            {"profile_picture": uploaded_picture},
        ),
        (
            "edit_password",
            {
                "old_password": "OldPassword123!",
                "new_password1": "NewPassword456!",
                "new_password2": "NewPassword456!",
            },
        ),
    ]

    for route, data in post_routes:
        response = context.test.client.post(
            reverse(route),
            data,
        )

        context.test.assertEqual(
            response.status_code,
            302,
            f"{route} should require login when submitted.",
        )

        # Confirm the unauthorized request changed nothing.
        context.user.refresh_from_db()
        profile.refresh_from_db()

        context.test.assertEqual(
            context.user.email,
            original_email,
        )

        context.test.assertTrue(
            context.user.check_password("OldPassword123!")
        )

        context.test.assertFalse(
            context.user.check_password("NewPassword456!")
        )

        current_picture = (
            profile.profile_picture.name
            if profile.profile_picture
            else ""
        )

        context.test.assertEqual(
            current_picture,
            original_picture,
        )
