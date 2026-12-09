from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from .llm_service import MAX_PROMPT_LENGTH
from .models import Movie, WatchlistItem


class AIRecommendationViewTest(TestCase):
    def setUp(self):
        cache.clear()

        User = get_user_model()

        self.user = User.objects.create_user(
            username="aiuser",
            password="TestPass123!",
        )

        self.movie = Movie.objects.create(
            title="Favorite Movie",
            tmdb_id=301,
        )

        WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
            watched=True,
            personal_rating=10,
        )

    def test_requires_authentication(self):
        response = self.client.post(
            reverse("ai_recommendations"),
            {"prompt": "Recommend a thriller"},
        )

        self.assertEqual(response.status_code, 401)

    def test_requires_post(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("ai_recommendations")
        )

        self.assertEqual(response.status_code, 405)

    def test_rejects_invalid_prompt(self):
        self.client.force_login(self.user)

        for prompt in (
            "   ",
            "x" * (MAX_PROMPT_LENGTH + 1),
        ):
            response = self.client.post(
                reverse("ai_recommendations"),
                {"prompt": prompt},
            )

            self.assertEqual(response.status_code, 400)

    @patch("movies.ai_views.llm_recommendations")
    def test_calls_llm_service_with_user_history(
        self,
        mock_recommendations,
    ):
        mock_recommendations.return_value = {
            "movies": [
                {
                    "tmdb_id": 500,
                    "title": "Recommended Movie",
                }
            ],
            "suggested": 1,
            "dropped": 0,
        }

        self.client.force_login(self.user)

        response = self.client.post(
            reverse("ai_recommendations"),
            {"prompt": "Recommend a thriller"},
        )

        self.assertEqual(response.status_code, 200)

        mock_recommendations.assert_called_once_with(
            "Recommend a thriller",
            favorite_titles=["Favorite Movie"],
            exclude_ids=[301],
            limit=5,
        )

        movie = response.json()["movies"][0]

        self.assertEqual(
            movie["detail_url"],
            reverse("movie_detail", args=[500]),
        )
        self.assertEqual(
            movie["add_url"],
            reverse(
                "add_search_movie_to_watchlist",
                args=[500],
            ),
        )

    @patch("movies.ai_views.llm_recommendations")
    def test_handles_service_failure(
        self,
        mock_recommendations,
    ):
        mock_recommendations.side_effect = RuntimeError(
            "Service unavailable"
        )

        self.client.force_login(self.user)

        response = self.client.post(
            reverse("ai_recommendations"),
            {"prompt": "Recommend a comedy"},
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["error"],
            "AI recommendations are unavailable right now.",
        )

    @patch("movies.ai_views.llm_recommendations")
    def test_limits_ai_requests_per_user(
        self,
        mock_recommendations,
    ):
        mock_recommendations.return_value = {
            "movies": [],
            "suggested": 0,
            "dropped": 0,
        }

        self.client.force_login(self.user)

        for _ in range(5):
            response = self.client.post(
                reverse("ai_recommendations"),
                {"prompt": "Recommend something"},
            )

            self.assertEqual(response.status_code, 200)

        response = self.client.post(
            reverse("ai_recommendations"),
            {"prompt": "Recommend something"},
        )

        self.assertEqual(response.status_code, 429)
        self.assertEqual(mock_recommendations.call_count, 5)
