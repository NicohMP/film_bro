import requests
import dotenv
from pathlib import Path
import os
from typing import Optional
from src.film_bro.models import Movie

dotenv.load_dotenv(Path(os.getcwd()) / ".env")

TOKEN = os.getenv("TMDB_READ_TOKEN")
BASE = "https://api.themoviedb.org/3"
SEARCH_ENDPOINT = "/search/movie"
POSTER_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"


def search_tmbd_movies(title: str, year: Optional[int] = None) -> list[dict]:
    """Return TMDB matches so the user can choose the intended film."""
    if not title.strip():
        return []

    params = {"query": title.strip()}
    if year is not None:
        params["primary_release_year"] = str(year)
    search_response = requests.get(
        url=BASE + SEARCH_ENDPOINT,
        headers=_read_headers(),
        params=params,
        timeout=(5, 20),
    )
    search_response.raise_for_status()
    return search_response.json()["results"]


def fetch_tmbd_id(title: str, year: Optional[int] = None) -> Optional[int]:
    results = search_tmbd_movies(title, year)

    if not results:
        return None

    return results[0]["id"]


def movie_from_tmdb_id(tmbd_id: int) -> Movie:

    endpoint = f"/movie/{tmbd_id}"
    resp = requests.get(
        url=BASE + endpoint,
        headers=_read_headers(),
        params={"append_to_response": "credits,keywords"},
        timeout=(5, 20),
    )

    resp.raise_for_status()
    data = resp.json()
    return Movie.from_json(data=data)


def fetch_tmbd_movie(title: str, year: Optional[int] = None) -> Movie:
    id = fetch_tmbd_id(title, year)
    if id is None:
        raise ValueError(f"No movie found in TMDB for {title} and ({year})")
    movie = movie_from_tmdb_id(tmbd_id=id)
    return movie


def get_recommendations_from_movie(
    movie_id: int,
    page: int = 1,
    language: str = "en-US",
    *,
    token: str | None = None,
    session: requests.Session | None = None,
) -> dict:
    """Return a recommendation page with lightweight movie results."""
    if page < 1:
        raise ValueError("La pagination TMDB commence à 1")
    requester = session if session is not None else requests
    resp = requester.get(
        url=f"{BASE}/movie/{movie_id}/recommendations",
        headers=_read_headers(token),
        params={"language": language, "page": page},
        timeout=(5, 20),
    )
    resp.raise_for_status()
    return resp.json()


def get_movie_keyword_ids(movie_id: int, *, token: str | None = None) -> set[int]:
    """Fetch only the keyword IDs needed for recommendation scoring."""
    resp = requests.get(
        url=f"{BASE}/movie/{movie_id}/keywords",
        headers=_read_headers(token),
        timeout=(5, 20),
    )
    resp.raise_for_status()
    return {keyword["id"] for keyword in resp.json()["keywords"]}


def get_movie_poster_path(movie_id: int, *, token: str | None = None) -> str:
    """Fetch a poster for an older library movie; empty means no poster exists."""
    resp = requests.get(
        url=f"{BASE}/movie/{movie_id}",
        headers=_read_headers(token),
        timeout=(5, 20),
    )
    resp.raise_for_status()
    return resp.json()["poster_path"] or ""


def poster_url(poster_path: str | None) -> str | None:
    """Build an image URL from TMDB's poster path."""
    return f"{POSTER_IMAGE_BASE}{poster_path}" if poster_path else None


def _read_headers(token: str | None = None) -> dict[str, str]:
    token = TOKEN if token is None else token
    if not token:
        raise ValueError("TMDB_READ_TOKEN est nécessaire pour contacter TMDB")
    return {"Authorization": f"Bearer {token}", "accept": "application/json"}
