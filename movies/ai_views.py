import requests

from django.core.cache import cache
from django.http import HttpResponseNotAllowed, JsonResponse
from django.urls import reverse

from .llm_service import MAX_PROMPT_LENGTH, llm_recommendations
from .models import WatchlistItem
from .services import get_highest_rated_history


AI_REQUEST_LIMIT = 5
AI_REQUEST_WINDOW = 60


def ai_recommendations(request):
    """Handle validated AI recommendation requests."""
    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    prompt = request.POST.get("prompt", "").strip()

    if not prompt:
        return JsonResponse(
            {"error": "Enter a movie preference."},
            status=400,
        )

    if len(prompt) > MAX_PROMPT_LENGTH:
        return JsonResponse(
            {
                "error": (
                    f"Prompt must be {MAX_PROMPT_LENGTH} "
                    "characters or fewer."
                )
            },
            status=400,
        )

    rate_limit_key = f"ai_recommendations:{request.user.pk}"
    request_count = cache.get(rate_limit_key, 0)

    if request_count >= AI_REQUEST_LIMIT:
        return JsonResponse(
            {
                "error": (
                    "Too many AI recommendation requests. "
                    "Please try again shortly."
                )
            },
            status=429,
        )

    cache.set(
        rate_limit_key,
        request_count + 1,
        AI_REQUEST_WINDOW,
    )

    history = get_highest_rated_history(request.user)
    favorite_titles = [
        movie["title"]
        for movie in history
        if movie.get("title")
    ]

    saved_ids = list(
        WatchlistItem.objects.filter(
            user=request.user,
            movie__tmdb_id__isnull=False,
        ).values_list(
            "movie__tmdb_id",
            flat=True,
        )
    )

    try:
        result = llm_recommendations(
            prompt,
            favorite_titles=favorite_titles,
            exclude_ids=saved_ids,
            limit=5,
        )
    except (RuntimeError, requests.RequestException):
        return JsonResponse(
            {
                "error": (
                    "AI recommendations are unavailable "
                    "right now."
                )
            },
            status=503,
        )

    for movie in result["movies"]:
        movie["detail_url"] = reverse(
            "movie_detail",
            args=[movie["tmdb_id"]],
        )
        movie["add_url"] = reverse(
            "add_search_movie_to_watchlist",
            args=[movie["tmdb_id"]],
        )

    return JsonResponse(result)