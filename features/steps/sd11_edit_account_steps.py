from behave import given, when, then
from django.contrib.auth.models import User
from django.urls import reverse
import uuid

@given("I have an account")
def step_have_account(context):
    unique_id = uuid.uuid4().hex[:8]

    context.user = User.objects.create_user(
        username=f"sd11user_{unique_id}",
        email=f"sd11user_{unique_id}@example.com",
        password="OldPassword123!"
    )

    context.add_cleanup(context.user.delete)

# --- View available account details to edit ---
@when("I click edit account details")
def step_click_edit_account(context):
    context.response = context.test.client.get(
        reverse("edit_account") # check later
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
        reverse("edit_email") # check later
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
        reverse("edit_email"), # check later
        {"email": context.new_email}
    )

# --- Edit and save profile picture ---
@then("I should see my updated email on my profile")
def step_verify_updated_email(context):
    context.user.refresh_from_db()
    context.test.assertEqual(context.user.email, context.new_email)

@when("I click edit profile picture")
def step_click_edit_picture(context):
    context.response = context.test.client.get(
        reverse("edit_profile_picture") # check later
    )

@then("I should see a place to upload a new profile picture")
def step_see_picture_form(context):
    context.test.assertEqual(context.response.status_code, 200)
    context.test.assertContains(context.response, 'type="file"')

@when("I upload a new profile picture")
def step_upload_picture(context):
    # a real test image will be added once the implementation establishes the profile-picture upload field
    context.scenario.skip(
        "Waiting for the profile-picture field and upload implementation."
    )

@when("I save my profile picture changes")
def step_save_picture(context):
    pass

@then("I should see my updated profile picture on my profile")
def step_verify_picture(context):
    pass

# --- Edit and save password ---
@when("I click edit password")
def step_click_edit_password(context):
    context.response = context.test.client.get(
        reverse("edit_password") # check later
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
        reverse("edit_password"), # check later
        {
            "old_password": "OldPassword123!",
            "new_password1": context.new_password,
            "new_password2": context.new_password,
        }
    )

@then("my new password should work")
def step_verify_new_password(context):
    context.user.refresh_from_db()
    context.test.assertTrue(
        context.user.check_password(context.new_password)
    )

@then("my old password should no longer work")
def step_verify_old_password(context):
    context.user.refresh_from_db()
    context.test.assertFalse(
        context.user.check_password("OldPassword123!")
    )