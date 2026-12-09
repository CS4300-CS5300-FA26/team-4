import json
import uuid
from unittest.mock import patch

from behave import given, when, then
from django.contrib.auth.models import User
from django.urls import reverse

# --- Mock AI recommendation responses ---

MOCK_AI_RESULTS = {
    "I want to watch a comedy": {
        "movies": [
            {"title": "Galaxy Quest", "tmdb_id": 501},
            {"title": "Groundhog Day", "tmdb_id": 502},
        ],
        "suggested": 2,
        "dropped": 0,
    },
    "feel-good sci-fi like The Martian": {
        "movies": [
            {"title": "The Martian", "tmdb_id": 500},
            {"title": "Galaxy Quest", "tmdb_id": 501},
        ],
        "suggested": 2,
        "dropped": 0,
    },
}

# helper function - mock the AI service

def mock_ai_recommendations(context):
    context.ai_patcher = patch(
        "movies.ai_views.llm_recommendations",
        side_effect=lambda prompt, **kwargs: (
            MOCK_AI_RESULTS[prompt]
        ),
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
            password="SecurePassword123!",
        )

        context.add_cleanup(context.user.delete)

    context.test.client.force_login(context.user)


@given("I am on the AI Recommendations page")
def step_open_ai_recommendations(context):
    context.response = context.test.client.get(
        reverse("recommendations_page")
    )

    context.test.assertEqual(context.response.status_code, 200)


# --- Receive recommendations related to my prompt ---
@when('I enter the request "{prompt}"')
def step_enter_request(context, prompt):
    context.recommendation_prompt = prompt


@when("I submit my recommendation request")
def step_submit_request(context):
    mock_ai_recommendations(context)

    context.response = context.test.client.post(
        reverse("ai_recommendations"),
        {"prompt": context.recommendation_prompt},
    )


@then("I should see a list of recommended movies or shows")
def step_see_recommendations(context):
    context.test.assertEqual(context.response.status_code, 200)

    data = context.response.json()
    expected = MOCK_AI_RESULTS[context.recommendation_prompt]

    actual_titles = [
        movie["title"] for movie in data["movies"]
    ]

    expected_titles = [
        movie["title"] for movie in expected["movies"]
    ]

    context.test.assertEqual(actual_titles, expected_titles)


@then("my prompt should be sent to the AI service")
def step_recommendations_match_prompt(context):
    context.mock_ai.assert_called_once()

    actual_prompt = context.mock_ai.call_args.args[0]

    context.test.assertEqual(
        actual_prompt,
        context.recommendation_prompt,
    )

# --- Submit an empty recommendation request ---
@when("I submit my recommendation request without entering text")
def step_submit_empty_request(context):
    mock_ai_recommendations(context)

    context.response = context.test.client.post(
        reverse("ai_recommendations"),
        {"prompt": ""},
    )


@then("I should see a message asking me to enter a request")
def step_empty_request_message(context):
    self_response = context.response.json()

    context.test.assertEqual(
        self_response["error"],
        "Enter a movie preference.",
    )


@then("no recommendation should be submitted")
def step_no_recommendation_submitted(context):
    context.test.assertFalse(context.mock_ai.called)

# --- Receive recommendations with reasons and availability checks ---
@then("I should see recommended titles")
def step_see_recommended_titles(context):
    context.test.assertEqual(context.response.status_code, 200)

    data = context.response.json()
    expected = MOCK_AI_RESULTS[context.recommendation_prompt]

    actual_titles = [
        movie["title"] for movie in data["movies"]
    ]

    expected_titles = [
        movie["title"] for movie in expected["movies"]
    ]

    context.test.assertEqual(actual_titles, expected_titles)

@then("the response should include recommendation counts")
def step_check_recommendation_counts(context):
    data = context.response.json()
    expected = MOCK_AI_RESULTS[context.recommendation_prompt]

    context.test.assertEqual(
        data["suggested"],
        expected["suggested"],
    )
    context.test.assertEqual(
        data["dropped"],
        expected["dropped"],
    )
