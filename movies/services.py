
"""Everything that talks to TMDB: details, search, trending and filters."""
# search_movies mirrors the search form's six fields one-to-one.
# pylint: disable=too-many-arguments,too-many-positional-arguments
from collections import Counter
import math

import requests
from django.conf import settings
from django.core.cache import cache
from django.db.models import Count, Q

from .models import WatchlistItem


# TMDB identifies genres by number. These are TMDB's movie genre ids.
GENRE_IDS = {
    "action": 28, "adventure": 12, "animation": 16, "comedy": 35, "crime": 80,
    "documentary": 99, "drama": 18, "family": 10751, "fantasy": 14,
    "history": 36, "horror": 27, "music": 10402, "mystery": 9648,
    "romance": 10749, "science fiction": 878, "thriller": 53, "war": 10752,
    "western": 37,
}

# Streaming services (TMDB "watch provider" ids) offered in the search filter
# A "|" means OR: some services have several plan tiers with separate ids.
PROVIDER_IDS = {
    "Netflix": 8, "Hulu": 15, "Amazon Prime Video": 9, "Disney+": 337,
    "HBO Max": 1899, "Apple TV": 350, "Paramount+": "2303|2616",
    "Peacock": "386|387",
}
_PROVIDERS_BY_LOWERCASE = {
    name.lower(): pid for name, pid in PROVIDER_IDS.items()}

TMDB_BASE = "https://api.themoviedb.org/3"
POSTER_BASE = "https://image.tmdb.org/t/p/w500"
CAST_LIMIT = 10
# Streaming availability differs by country. We only show US results for now.
WATCH_REGION = 'US'
# Ignores movies with a handful of votes, so ratings mean something.
MIN_VOTES = 50
MAX_PAGE = 500  # TMDB rejects page numbers above 500
TIME_WINDOWS = ("day", "week")  # TMDB's two trending windows
# how many of the user's movies we ask TMDB about (one request each)
MAX_SEEDS = 5

# -- Movie Details -------------------------------------------------------


def fetch_movie(tmdb_id):
    """Ask TMDB for one movie and return the raw answer."""
    if not settings.TMDB_API_KEY:
        raise RuntimeError("TMDB_API_KEY is not set. See the README.")
    response = requests.get(f"{TMDB_BASE}/movie/{tmdb_id}",
                            # asks TMDB to include the cast in the same answer
                            params={"api_key": settings.TMDB_API_KEY,
                                    "append_to_response":
                                    "credits,watch/providers"},
                            timeout=10,
                            )

    response.raise_for_status()  # turns 401/404/500 into an error we can catch
    return response.json()


def _names(items, limit=None, key="name"):
    """Pulls the "name" out of each dict in a list, ignoring anything odd."""
    if not isinstance(items, list):
        return []
    names = [i[key] for i in items if isinstance(i, dict) and i.get(key)]
    return names[:limit] if limit else names


def _providers(block):
    """Names of subscription (flatrate) services for WATCH_REGION, or [] if
    none.
    """
    if not isinstance(block, dict):
        return []
    results = block.get('results')
    region = results.get(WATCH_REGION) if isinstance(results, dict) else None
    if not isinstance(region, dict):
        return []
    return _names(region.get('flatrate'), key="provider_name")


def build_movie_context(data):
    """Turn raw answer into dictionary, uses .get() so a missing field never
    crashes the page.
    """
    poster_path = data.get("poster_path")
    rating = data.get("vote_average")
    credit_info = data.get("credits")
    cast = credit_info.get("cast") if isinstance(credit_info, dict) else []
    return {
        "title": data.get("title"),
        "release_year": (data.get("release_date") or "")[:4],
        "overview": data.get("overview"),
        "poster_url": f"{POSTER_BASE}{poster_path}" if poster_path else None,
        "genres": _names(data.get("genres")),
        "cast": _names(cast, CAST_LIMIT),
        "rating": round(rating, 1) if rating is not None else None,
        "where_to_watch": _providers(data.get("watch/providers")),
    }

# -- Search & filter ------------------------------------------------


def _clean_year(year):
    """A 4-digit year as a string, or None if it isn't one."""
    text = str(year or "").strip()
    return text if len(text) == 4 and text.isdigit() else None


def _clean_rating(rating):
    """A rating between 0 and 10, or None if it isn't one."""
    try:
        value = float(rating)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) and 0 <= value <= 10 else None


def _number(value):
    """A real, finit number from TMDB data, or 0 if it is missing or odd."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    return value if math.isfinite(value) else 0


def _year_of(release_date):
    """The year part of a TMDB date."""
    return release_date[:4] if isinstance(release_date, str) else ""


def _clean_provider(provider):
    """A TMDB watch-provider id for a service name like 'Netflix' or None."""
    return _PROVIDERS_BY_LOWERCASE.get(str(provider or "").strip().lower())


def _clean_genre(genre):
    """A TMDB genre id for a genre name like "Drama", or None if unknown."""
    return GENRE_IDS.get(str(genre or "").strip().lower())


def _clean_page(page):
    """A page number betweeen 1 and MAX_PAGE; anything else becomes 1."""
    try:
        number = int(page)
    except (TypeError, ValueError):
        return 1
    return min(number, MAX_PAGE) if number >= 1 else 1


def _get(path, params):
    """Call TMDB with key. Same failure behavior as fetch_movie."""
    if not settings.TMDB_API_KEY:
        raise RuntimeError("TMDB_API_KEY is not set. See the README")
    response = requests.get(
        f"{TMDB_BASE}{path}",
        params={"api_key": settings.TMDB_API_KEY, **params},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def _clean_time_window(window):
    """'day' or 'week'; anything else becomes 'week'."""
    text = str(window or "").strip().lower()
    return text if text in TIME_WINDOWS else "week"


def fetch_trending_movies(time_window='week', page=1):
    """Movies that are popular right now, from TMDB's trending list. Returns
    raw JSON; pass it to build_search_results.
    """
    window = _clean_time_window(time_window)
    return _get(f"/trending/movie/{window}", {"page": _clean_page(page)})


def search_movies(query="", genre=None, year=None, min_rating=None, page=1,
                  provider=None):
    """Find movies by title and/or genre, year and minimum rating."""
    query = (query or "").strip()
    genre_id = _clean_genre(genre)
    year = _clean_year(year)
    min_rating = _clean_rating(min_rating)
    page = _clean_page(page)
    provider_id = _clean_provider(provider)

    if query:
        params = {"query": query, "page": page}
        if year:
            params["primary_release_year"] = year
        data = _get("/search/movie", params)
        if not isinstance(data, dict):  # a successful but malformed reply
            data = {}
        results = data.get("results")
        results = results if isinstance(results, list) else []
        # skip odd entries
        results = [m for m in results if isinstance(m, dict)]
        if genre_id:
            results = [m for m in results
                       if isinstance(m.get("genre_ids"), list)
                       and genre_id in m["genre_ids"]]
        if min_rating is not None:
            results = [m for m in results
                       if _number(m.get("vote_average")) >= min_rating
                       and _number(m.get("vote_count")) >= MIN_VOTES]
        filtered = bool(genre_id or min_rating is not None)
        return {**data, "results": results, "filtered": filtered,
                "page_total_results": len(results),
                "provider_ignored": bool(provider_id)}

    if not (genre_id or year or min_rating is not None or provider_id):
        return {"page": 1, "results": [], "total_pages": 0, "total_results": 0}

    params = {"page": page, "sort_by": "popularity.desc",
              "vote_count.gte": MIN_VOTES}
    if genre_id:
        params["with_genres"] = genre_id
    if year:
        params["primary_release_year"] = year
    if min_rating is not None:
        params["vote_average.gte"] = min_rating
    if provider_id:
        params["with_watch_providers"] = provider_id
        params["watch_region"] = WATCH_REGION
        params["with_watch_monetization_types"] = "flatrate"
    return _get("/discover/movie", params)


def build_search_results(data):
    """Turn TMDB's search reply into simple dicts the Search page can loop
    over.
    """
    results = data.get("results") if isinstance(data, dict) else None
    if not isinstance(results, list):
        return []
    movies = []
    for item in results:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        poster_path = item.get("poster_path")
        movies.append({
            "tmdb_id": item["id"],
            "title": item.get("title") or "",
            "release_year": _year_of(item.get("release_date")),
            "poster_url":
                f"{POSTER_BASE}{poster_path}" if poster_path else None,
            "rating": item.get("vote_average"),
        })
    return movies

# --- Recommendations -------------------------------------------------------


def _clean_ids(ids):
    """Unique, positive whole-number TMDB ids in order; the rest is dropped."""
    cleaned = []
    for value in ids if isinstance(ids, (list, tuple)) else []:
        if isinstance(value, bool):
            continue
        if isinstance(value, int):
            number = value
        elif (isinstance(value, str) and value.strip().isascii()
              and value.strip().isdigit() and len(value.strip()) <= 9):
            # "7" is fine; "2.5" or "-3" is not an id
            number = int(value.strip())
        else:
            # floats, decimals and everything else are rejected, not truncated
            continue
        if 0 < number < 10**9 and number not in cleaned:
            cleaned.append(number)
    return cleaned


def _add_recommendations(found, results, skip):
    """Add one favorite's recommendations to found, once per movie."""
    counted = set()
    for movie in results if isinstance(results, list) else []:
        if not isinstance(movie, dict):
            continue
        movie_id = movie.get("id")
        if (isinstance(movie_id, bool) or not isinstance(movie_id, int)
                or movie_id in skip or movie_id in counted):
            continue
        counted.add(movie_id)
        if movie_id in found:
            found[movie_id][1] += 1
        else:
            found[movie_id] = [movie, 1]


def recommended_movies(tmdb_ids, exclude_ids=(), limit=20):
    """Movies TMDB recommends based on titles the user rated highly."""
    favorites = _clean_ids(tmdb_ids)
    seeds = favorites[:MAX_SEEDS]  # only these are sent to TMDB
    # but none of the favorites are ever recommended
    skip = set(favorites) | set(_clean_ids(exclude_ids))
    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
        limit = 20

    found = {}  # TMDB id => [movie, how many favorites it was recommended for]
    for seed in seeds:
        try:
            data = _get(f"/movie/{seed}/recommendations", {"page": 1})
        except requests.HTTPError as exc:
            if exc.response is not None and exc.response.status_code == 404:
                # TMDB doesn't know this movie; the other favorites still count
                continue
            raise
        results = data.get("results") if isinstance(data, dict) else None
        _add_recommendations(found, results, skip)

    ranked = sorted(
        found.values(),
        key=lambda pair: (-pair[1], -_number(pair[0].get("vote_average"))),
    )
    movies = [movie for movie, _ in ranked][:limit]
    return {"page": 1, "results": movies, "total_results": len(ranked)}


# --- Sprint 3: Viewing Statistics ------------------------------------------

# Count watched movies and determine the user's most-watched genres.
# Genres come from TMDB because our Movie model does not store them.
def build_viewing_stats(user):
    totals = WatchlistItem.objects.filter(user=user).aggregate(
        total_saved=Count('id'),
        total_to_watch=Count('id', filter=Q(watched=False)),
        total_rated=Count(
            'id',
            filter=Q(personal_rating__isnull=False),
        ),
    )

    watched_items = (
        WatchlistItem.objects
        .filter(user=user, watched=True)
        .select_related("movie")
    )

    genre_counts = Counter()

    for item in watched_items:
        tmdb_id = item.movie.tmdb_id

        # Movies without a TMDB id still count as watched,but have no genre
        # lookup.
        if not tmdb_id:
            continue

        cache_key = f"movie_genres_{tmdb_id}"
        genres = cache.get(cache_key)

        if genres is None:
            try:
                movie_data = fetch_movie(tmdb_id)
            except (RuntimeError, requests.RequestException):
                continue

            genres = movie_data.get("genres", [])
            if not isinstance(genres, list):
                genres = []

            # Cache genre data for 24 hours to avoid repeated TMDB calls.
            cache.set(cache_key, genres, 60 * 60 * 24)

        for genre in genres:
            if not isinstance(genre, dict):
                continue
            name = genre.get("name")
            if name:
                genre_counts[name] += 1

    genres = [
        {"genre": name, "count": count}
        for name, count in genre_counts.most_common()
    ]

    return {
        **totals,
        "total_watched": watched_items.count(),
        "genre_counts": genres,
        "top_genre": genres[0]["genre"] if genres else None,
    }


# --- Sprint 3: Recommendation History --------------------------------------

# Return the user's highest-rated watched movies for recommendation seeds.
def get_highest_rated_history(user, limit=5):
    items = (
        WatchlistItem.objects
        .filter(
            user=user,
            watched=True,
            personal_rating__isnull=False,
        )
        .select_related("movie")
        .order_by("-personal_rating", "-watched_at")[:limit]
    )

    return [
        {
            "movie_id": item.movie.id,
            "tmdb_id": item.movie.tmdb_id,
            "title": item.movie.title,
            "personal_rating": item.personal_rating,
        }
        for item in items
    ]
