"""Shared helpers for the Streamlit pages."""

import os
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Iterator, TypedDict

import streamlit as st

from .database import DEFAULT_DB_PATH, connect, initialize_database
from .models import LibraryBrowseItem, Movie
from .recommendation.models import RecoMovie
from .services import LibraryService

MOVIE_PAGE = "app_pages/movie.py"


class MoviePreview(TypedDict):
    id: int
    title: str
    overview: str
    release_date: str
    vote_avg: float | None
    vote_count: int | None
    poster_path: str | None


@contextmanager
def open_library() -> Iterator[LibraryService]:
    database_path = Path(os.getenv("FILM_BRO_DB_PATH", str(DEFAULT_DB_PATH)))
    with closing(connect(database_path)) as connection:
        initialize_database(connection)
        yield LibraryService(connection)


def preview_from_movie(movie: Movie | RecoMovie | LibraryBrowseItem) -> MoviePreview:
    return {
        "id": movie.id,
        "title": movie.title,
        "overview": movie.overview,
        "release_date": movie.release_date or "",
        "vote_avg": movie.vote_avg,
        "vote_count": movie.vote_count,
        "poster_path": movie.poster_path,
    }


def preview_from_search_result(result: dict) -> MoviePreview:
    return {
        "id": int(result["id"]),
        "title": result.get("title") or result.get("original_title") or "Untitled film",
        "overview": result.get("overview") or "",
        "release_date": result.get("release_date") or "",
        "vote_avg": result.get("vote_average"),
        "vote_count": result.get("vote_count") or 0,
        "poster_path": result.get("poster_path"),
    }


def community_rating(movie: MoviePreview) -> str:
    average = movie["vote_avg"]
    return (
        f"{average:.1f}/10"
        if average is not None and (movie["vote_count"] or 0) > 0
        else "Not rated"
    )


def open_movie(movie_id: int, *, from_page: str, preview: MoviePreview | None = None) -> None:
    st.session_state.movie_preview = preview
    st.session_state.movie_return_page = from_page
    st.switch_page(MOVIE_PAGE, query_params={"id": str(movie_id)})
