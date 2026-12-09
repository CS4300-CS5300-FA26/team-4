import requests

from django.core.cache import cache
from django.http import HttpResponseNotAllowed, JsonResponse
from django.urls import reverse

from .llm_service import MAX_PROMPT_LENGTH, llm_recommendations
from .models import WatchlistItem
from .services import get_highest_rated_history

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_safe


AI_REQUEST_LIMIT = 5
AI_REQUEST_WINDOW = 60

@login_required(login_url="login")
@require_safe
def ai_recommendations_page(request):
    return render(
        request,
        "movies/ai_recommendations.html",
        {"max_prompt_length": MAX_PROMPT_LENGTH},
    )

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

    if cache.add(
        rate_limit_key,
        1,
        AI_REQUEST_WINDOW,
    ):
        request_count = 1
    else:
        request_count = cache.incr(rate_limit_key)

    if request_count > AI_REQUEST_LIMIT:
        return JsonResponse(
            {
                "error": (
                    "Too many AI recommendation requests. "
                    "Please try again shortly."
                )
            },
            status=429,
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
    except (RuntimeError, requests.RequestException) as exc:
        print("AI error type:", type(exc).__name__)

        response = getattr(exc, "response", None)

        if response is not None:
            print("API HTTP status:", response.status_code)

            try:
                error = response.json().get("error", {})

                if isinstance(error, dict):
                    print("API error code:", error.get("code"))
                    print("API error type:", error.get("type"))
            except ValueError:
                pass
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
