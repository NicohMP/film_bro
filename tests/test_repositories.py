import sqlite3
from collections.abc import Callable

import pytest

from src.film_bro.database import connect, initialize_database
from src.film_bro.models import (
    Actor,
    Director,
    LibraryEntry,
    Movie,
    MovieGenre,
    MovieKeyword,
)
from src.film_bro.repositories import LibraryRepository, MovieRepository


@pytest.fixture
def connection(tmp_path):
    connection = connect(tmp_path / "film_bro_test.db")
    initialize_database(connection)

    yield connection

    connection.close()


@pytest.fixture
def movie_repo(connection) -> MovieRepository:
    return MovieRepository(connection)


@pytest.fixture
def library_repo(connection) -> LibraryRepository:
    return LibraryRepository(connection)


@pytest.fixture
def movie_factory() -> Callable[[int, str], Movie]:
    def make_movie(movie_id: int = 1, title: str = "Test Movie") -> Movie:
        return Movie(
            id=movie_id,
            title=title,
            overview=f"Overview for {title}.",
            vote_avg=5.2,
            vote_count=1,
            release_date="2025-01-02",
            poster_path="/dzbfczjbnfcazojncazjo.org",
            genres=[
                MovieGenre(id=movie_id * 10 + 1, name="Comedy"),
                MovieGenre(id=movie_id * 10 + 2, name="Drama"),
            ],
            keywords=[
                MovieKeyword(id=movie_id * 10 + 3, name="friendship"),
                MovieKeyword(id=movie_id * 10 + 4, name="mystery"),
            ],
            cast=[
                Actor(id=movie_id * 10 + 5, name="First Actor"),
                Actor(id=movie_id * 10 + 6, name="Second Actor"),
            ],
            director=Director(id=movie_id * 10 + 7, name="Test Director"),
        )

    return make_movie


def test_save_and_get_movie_round_trip(
    movie_repo: MovieRepository, connection, movie_factory
):
    movie = movie_factory()

    with connection:
        movie_repo.save(movie)

    assert movie_repo.get_movie(movie.id) == movie


def test_movie_without_director_round_trips_and_clears_old_credit(
    movie_repo: MovieRepository, connection, movie_factory
):
    movie = movie_factory()
    with connection:
        movie_repo.save(movie)
        movie.director = None
        movie_repo.save(movie)

    assert movie_repo.get_movie(movie.id) == movie
    assert connection.execute(
        "SELECT COUNT(*) FROM movie_credits WHERE movie_id = ? AND role = 'director'",
        (movie.id,),
    ).fetchone()[0] == 0


def test_get_missing_movie_returns_none(movie_repo):
    assert movie_repo.get_movie(12345) is None


def test_exists_returns_false_for_missing_movie(movie_repo):
    assert movie_repo.exists(12345) is False


def test_exists_returns_true_after_save(movie_repo, connection, movie_factory):
    movie = movie_factory()

    with connection:
        movie_repo.save(movie)

    assert movie_repo.exists(movie.id) is True


def test_saving_existing_movie_replaces_its_metadata(
    movie_repo, connection, movie_factory
):
    original_movie = movie_factory()
    updated_movie = Movie(
        id=original_movie.id,
        title="Updated Movie",
        overview="A different overview.",
        vote_avg=9.1,
        vote_count=2200,
        release_date="2026-03-04",
        poster_path="/zofjnzejofbnérjofbnr.org",
        genres=[MovieGenre(id=100, name="Science Fiction")],
        keywords=[MovieKeyword(id=101, name="space travel")],
        cast=[Actor(id=102, name="New Actor")],
        director=Director(id=103, name="New Director"),
    )

    with connection:
        movie_repo.save(original_movie)
        movie_repo.save(updated_movie)

    assert movie_repo.get_movie(original_movie.id) == updated_movie


def test_unknown_poster_does_not_erase_a_stored_path(
    movie_repo, connection, movie_factory
):
    movie = movie_factory()
    with connection:
        movie_repo.save(movie)
        movie.poster_path = None
        movie_repo.save(movie)

    assert movie_repo.get_movie(movie.id).poster_path == "/dzbfczjbnfcazojncazjo.org"


def test_save_deduplicates_repeated_cast_members(movie_repo, connection, movie_factory):
    movie = movie_factory()
    duplicate_actor = movie.cast[0]
    movie.cast.insert(1, duplicate_actor)

    with connection:
        movie_repo.save(movie)

    stored_movie = movie_repo.get_movie(movie.id)
    assert stored_movie is not None
    assert stored_movie.cast == [
        duplicate_actor,
        movie.cast[2],
    ]


def test_get_many_with_no_ids_returns_empty_list(movie_repo):
    assert movie_repo.get_many([]) == []


def test_get_many_preserves_requested_order_and_duplicates(
    movie_repo, connection, movie_factory
):
    first_movie = movie_factory(1, "First Movie")
    second_movie = movie_factory(2, "Second Movie")

    with connection:
        movie_repo.save(first_movie)
        movie_repo.save(second_movie)

    movies = movie_repo.get_many(
        [second_movie.id, 999, first_movie.id, second_movie.id]
    )

    assert movies == [second_movie, first_movie, second_movie]


def test_library_entry_save_and_get_round_trip(
    movie_repo, library_repo, connection, movie_factory
):
    movie = movie_factory()
    entry = LibraryEntry(
        movie_id=movie.id,
        status="watched",
        liked=None,
        rejected=False,
        rating=7,
    )

    with connection:
        movie_repo.save(movie)
        library_repo.save(entry)

    assert library_repo.get(movie.id) == entry


def test_get_missing_library_entry_returns_none(library_repo):
    assert library_repo.get(12345) is None


def test_saving_existing_library_entry_updates_instead_of_duplicating(
    movie_repo, library_repo, connection, movie_factory
):
    movie = movie_factory()
    initial_entry = LibraryEntry(movie.id, "watchlist", None, None, None)
    updated_entry = LibraryEntry(movie.id, "watched", True, False, 9)

    with connection:
        movie_repo.save(movie)
        library_repo.save(initial_entry)
        library_repo.save(updated_entry)

    assert library_repo.get(movie.id) == updated_entry
    assert library_repo.list_all() == [updated_entry]


def test_list_all_and_list_by_status_return_matching_entries(
    movie_repo, library_repo, connection, movie_factory
):
    watchlist_movie = movie_factory(1, "Watchlist Movie")
    watched_movie = movie_factory(2, "Watched Movie")
    dismissed_movie = movie_factory(3, "Dismissed Movie")
    entries = [
        LibraryEntry(watchlist_movie.id, "watchlist", None, None, None),
        LibraryEntry(watched_movie.id, "watched", True, False, 8),
        LibraryEntry(dismissed_movie.id, "dismissed", False, True, None),
    ]

    with connection:
        for movie in [watchlist_movie, watched_movie, dismissed_movie]:
            movie_repo.save(movie)
        for entry in entries:
            library_repo.save(entry)

    assert {entry.movie_id for entry in library_repo.list_all()} == {
        entry.movie_id for entry in entries
    }
    assert library_repo.list_by_status("watched") == [entries[1]]
    assert library_repo.list_by_status("watchlist") == [entries[0]]
    assert library_repo.list_by_status("dismissed") == [entries[2]]


def test_browse_items_load_display_fields_with_one_query(
    movie_repo, library_repo, connection, movie_factory
):
    watched = movie_factory(1, "Watched film")
    watchlist = movie_factory(2, "Watchlist film")
    watchlist.poster_path = None
    with connection:
        movie_repo.save(watched)
        movie_repo.save(watchlist)
        library_repo.save(LibraryEntry(watched.id, "watched", True, False, 8))
        library_repo.save(LibraryEntry(watchlist.id, "watchlist", None, None, None))

    statements = []
    connection.set_trace_callback(statements.append)
    browse_items = library_repo.list_browse_items()
    connection.set_trace_callback(None)

    assert len(statements) == 1
    by_id = {item.id: item for item in browse_items}
    assert by_id[watched.id].title == "Watched film"
    assert by_id[watched.id].rating == 8
    assert by_id[watched.id].liked is True
    assert by_id[watched.id].poster_path == watched.poster_path
    assert by_id[watchlist.id].status == "watchlist"
    assert by_id[watchlist.id].poster_path is None
    assert by_id[watchlist.id].created_at


def test_mark_watched_update_rating_and_like_update_the_entry(
    movie_repo, library_repo, connection, movie_factory
):
    movie = movie_factory()
    entry = LibraryEntry(movie.id, "watchlist", None, None, None)

    with connection:
        movie_repo.save(movie)
        library_repo.save(entry)
        library_repo.mark_watched(movie.id)
        library_repo.update_rating(movie.id, 9)
        library_repo.like(movie.id)

    assert library_repo.get(movie.id) == LibraryEntry(
        movie_id=movie.id,
        status="watched",
        liked=True,
        rejected=None,
        rating=9,
    )


def test_dismiss_clears_rating_and_liked(
    movie_repo: MovieRepository,
    library_repo: LibraryRepository,
    connection,
    movie_factory,
):
    movie: Movie = movie_factory()
    entry = LibraryEntry(movie.id, "watched", True, False, 8)

    with connection:
        movie_repo.save(movie)
        library_repo.save(entry)
        library_repo.dismiss(movie.id)

    assert library_repo.get(movie.id) == LibraryEntry(
        movie_id=movie.id,
        status="dismissed",
        liked=False,
        rejected=True,
        rating=None,
    )


def test_remove_deletes_library_entry_but_preserves_movie(
    movie_repo, library_repo, connection, movie_factory
):
    movie = movie_factory()
    entry = LibraryEntry(movie.id, "watchlist", None, None, None)

    with connection:
        movie_repo.save(movie)
        library_repo.save(entry)
        library_repo.remove(movie.id)

    assert library_repo.get(movie.id) is None
    assert movie_repo.get_movie(movie.id) == movie


def test_library_entry_requires_an_existing_movie(library_repo, connection):
    entry = LibraryEntry(999, "watchlist", None, None, None)

    with pytest.raises(sqlite3.IntegrityError):
        with connection:
            library_repo.save(entry)


@pytest.mark.parametrize(
    "entry",
    [
        LibraryEntry(1, "watchlist", None, None, 5),
        LibraryEntry(1, "watched", True, True, 5),
        LibraryEntry(1, "dismissed", False, False, None),
    ],
)
def test_database_rejects_invalid_library_entries(
    entry, movie_repo, library_repo, connection, movie_factory
):
    movie = movie_factory()

    with connection:
        movie_repo.save(movie)

    with pytest.raises(sqlite3.IntegrityError):
        with connection:
            library_repo.save(entry)


def test_movie_with_library_entry_cannot_be_deleted(
    movie_repo, library_repo, connection, movie_factory
):
    movie = movie_factory()
    entry = LibraryEntry(movie.id, "watchlist", None, None, None)

    with connection:
        movie_repo.save(movie)
        library_repo.save(entry)

    with pytest.raises(sqlite3.IntegrityError):
        with connection:
            connection.execute("DELETE FROM movies WHERE id = ?", (movie.id,))
