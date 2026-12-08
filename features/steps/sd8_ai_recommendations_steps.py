from behave import given, when, then
from django.contrib.auth.models import User
from django.urls import reverse
from unittest.mock import patch
import uuid

# --- Mock AI recommendation responses ---

MOCK_RECOMMENDATIONS = [
    {
        "title": "The Martian",
        "reason": "A funny and uplifting science-fiction adventure."
    },
    {
        "title": "Galaxy Quest",
        "reason": "A feel-good science-fiction comedy."
    },
]

# helper function - mock the AI service

def mock_ai_recommendations(context):
    context.ai_patcher = patch(
        "recommendations.views.get_ai_recommendations", # check later
        return_value=MOCK_RECOMMENDATIONS
    )

    context.mock_ai = context.ai_patcher.start()
    context.add_cleanup(context.ai_patcher.stop)

@given("I am logged into my account")
def step_logged_in(context):
    if not hasattr(context, "user"):
        unique_id = uuid.uuid4().hex[:8]
        context.user = User.objects.create_user(
            username=f"sd8user_{unique_id}",
            email=f"sd8user_{unique_id}@example.com",
            password="SecurePassword123!"
        )
        context.add_cleanup(context.user.delete)

    context.test.client.force_login(context.user)

@given("I am on the AI Recommendations page")
def step_open_ai_recommendations(context):
    context.response = context.test.client.get(
        reverse("ai_recommendations") # replace with actual url name
    )

    context.test.assertEqual(
        context.response.status_code,
        200
    )

# --- Receive recommendations related to my prompt ---
@when('I enter the request "{prompt}"')
def step_enter_request(context, prompt):
    context.recommendation_prompt = prompt

@when("I submit my recommendation request")
def step_submit_request(context):
    mock_ai_recommendations(context)

    context.response = context.test.client.post(
        reverse("ai_recommendations"),
        {
            "prompt": context.recommendation_prompt
        }
    )

@then("I should see a list of recommended movies or shows")
def step_see_recommendations(context):
    context.test.assertEqual(
        context.response.status_code,
        200
    )

    for recommendation in MOCK_RECOMMENDATIONS:
        context.test.assertContains(
            context.response,
            recommendation["title"]
        )

@then("the recommendations should relate to my request")
def step_recommendations_match_prompt(context):
    context.mock_ai.assert_called_once_with(
        context.recommendation_prompt
    )

# --- Submit an empty recommendation request ---
@when("I submit my recommendation request without entering text")
def step_submit_empty_request(context):
    mock_ai_recommendations(context)

    context.response = context.test.client.post(
        reverse("ai_recommendations"),
        {
            "prompt": ""
        }
    )

@then("I should see a message asking me to enter a request")
def step_empty_request_message(context):
    page_content = context.response.content.decode("utf-8").lower()

    context.test.assertTrue(
        any(message in page_content for message in [
            "enter a request",
            "please enter a request",
            "enter a prompt"
        ]),
        "Expected a message asking the user to enter a request."
    )

@then("no recommendation should be submitted")
def step_no_recommendation_submitted(context):
    context.test.assertFalse(
        context.mock_ai.called,
        "The AI service should not be called for an empty prompt."
    )

# --- Receive recommendations with reasons and availability checks ---
@then("I should see recommended titles")
def step_see_recommended_titles(context):
    context.test.assertEqual(
        context.response.status_code,
        200
    )

    for recommendation in MOCK_RECOMMENDATIONS:
        context.test.assertContains(
            context.response,
            recommendation["title"]
        )

@then("each recommendation should include a short reason")
def step_recommendations_include_reasons(context):
    for recommendation in MOCK_RECOMMENDATIONS:
        context.test.assertContains(
            context.response,
            recommendation["reason"]
        )

@then("the system should check whether each title exists")
def step_check_title_existence(context):
    # pending backend implementation.
    # need to know which movie database lookup function team implements before testing this behavior
    context.scenario.skip(
        "Waiting for the movie/show existence-check implementation."
    )
