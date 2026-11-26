import csv
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import Mock
from zipfile import ZipFile

import pytest
import requests
from streamlit.testing.v1 import AppTest

from src.film_bro.database import connect, initialize_database
from src.film_bro.models import Director, LibraryEntry, Movie
from src.film_bro.recommendation import Recommendation, RecoMovie
from src.film_bro.repositories import LibraryRepository, MovieRepository


APP_PATH = Path(__file__).resolve().parents[1] / "streamlit_app.py"


@pytest.fixture
def app_database(tmp_path, monkeypatch):
    path = tmp_path / "library.db"
    monkeypatch.setenv("FILM_BRO_DB_PATH", str(path))
    return path


def movie(movie_id=123, title="Pulp Fiction", poster_path="/film.jpg"):
    return Movie(
        id=movie_id,
        title=title,
        overview=f"An overview for {title}.",
        release_date="1994-10-14",
        genres=[],
        keywords=[],
        cast=[],
        director=Director(movie_id + 1000, "A director"),
        vote_avg=8.5,
        vote_count=1000,
        poster_path=poster_path,
    )


def saved_entry(database_path, film, status="watched", rating=9, liked=None):
    connection = connect(database_path)
    try:
        initialize_database(connection)
        with connection:
            MovieRepository(connection).save(film)
            LibraryRepository(connection).save(
                LibraryEntry.from_flags(
                    film.id,
                    watched=status == "watched",
                    watchlist=status == "watchlist",
                    liked=liked,
                    rejected=status == "dismissed",
                    rating=rating,
                )
            )
    finally:
        connection.close()


def open_detail(app, movie_id):
    app.switch_page("app_pages/movie.py")
    app.query_params["id"] = str(movie_id)
    return app.run()


def letterboxd_zip_bytes():
    buffer = BytesIO()
    tables = {
        "ratings.csv": (["Letterboxd URI", "Rating"], [["boxd:watched", 4.5]]),
        "watched.csv": (
            ["Name", "Year", "Letterboxd URI"],
            [["Imported film", 2020, "boxd:watched"]],
        ),
        "watchlist.csv": (["Name", "Year", "Letterboxd URI"], []),
    }
    with ZipFile(buffer, "w") as archive:
        for filename, (columns, rows) in tables.items():
            text = StringIO()
            writer = csv.writer(text)
            writer.writerow(columns)
            writer.writerows(rows)
            archive.writestr(f"letterboxd-user/{filename}", text.getvalue())
    return buffer.getvalue()


def test_letterboxd_page_previews_zip_and_imports_on_click(app_database, monkeypatch):
    lookup = Mock(return_value=77)
    imported_movie = movie(77, "Imported film")
    imported_movie.director = None
    details = Mock(return_value=imported_movie)
    monkeypatch.setattr("src.film_bro.import_letterboxd.fetch_tmbd_id", lookup)
    monkeypatch.setattr("src.film_bro.import_letterboxd.movie_from_tmdb_id", details)

    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    app.switch_page("app_pages/import_letterboxd.py").run()
    assert not app.exception
    assert app.title[0].value == "Import from Letterboxd"
    assert len(app.file_uploader) == 1
    assert not app.button

    app.file_uploader(key="letterboxd_zip").upload(
        "letterboxd-export.zip", letterboxd_zip_bytes()
    ).run()
    assert not app.exception
    assert [metric.value for metric in app.metric] == ["1", "1", "0"]
    assert not app.success
    lookup.assert_not_called()

    app.button(key="letterboxd_import").click().run()
    assert not app.exception
    assert "Added 1 watched film" in app.success[0].value
    lookup.assert_called_once_with("Imported film", 2020)
    details.assert_called_once_with(77)

    connection = connect(app_database)
    try:
        assert LibraryRepository(connection).get(77).rating == 9
        assert MovieRepository(connection).get_movie(77).director is None
    finally:
        connection.close()


def test_letterboxd_page_shows_invalid_zip_error(app_database):
    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    app.switch_page("app_pages/import_letterboxd.py").run()
    app.file_uploader(key="letterboxd_zip").upload(
        "letterboxd-export.zip", b"not a zip"
    ).run()
    assert not app.exception
    assert "valid Letterboxd ZIP" in app.error[0].value
    assert not app.button


def test_search_choose_exact_film_then_save_like_and_rate(app_database, monkeypatch):
    chosen = movie(456, "Pulp Fiction")
    results = [
        {
            "id": 123,
            "title": "Pulp Fiction",
            "overview": "A different film.",
            "release_date": "2005-01-01",
            "vote_average": 4.5,
            "vote_count": 20,
            "poster_path": None,
        },
        {
            "id": 456,
            "title": "Pulp Fiction",
            "overview": chosen.overview,
            "release_date": chosen.release_date,
            "vote_average": chosen.vote_avg,
            "vote_count": chosen.vote_count,
            "poster_path": chosen.poster_path,
        },
    ]
    search = Mock(return_value=results)
    details = Mock(return_value=chosen)
    monkeypatch.setattr("src.film_bro.tmdb_client.search_tmbd_movies", search)
    monkeypatch.setattr("src.film_bro.tmdb_client.movie_from_tmdb_id", details)

    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    assert not app.exception
    assert "No watched films yet" in app.info[0].value
    app.switch_page("app_pages/search.py").run()
    app.text_input(key="search_query").set_value("Pulp Fiction")
    app.button(key="search_submit").click().run()
    assert not app.exception
    search.assert_called_once_with("Pulp Fiction", None)
    assert len(app.button) == 3  # Search plus two distinct film results.

    app.button(key="search_open_456_1").click().run()
    assert not app.exception
    assert app.query_params["id"] == "456"
    assert app.title[0].value == "Pulp Fiction"
    assert app.metric[0].value == "8.5/10"
    assert app.button(key="movie_like").disabled
    assert any("Directed by A director" in caption.value for caption in app.caption)
    details.assert_called_once_with(456)

    # AppTest needs an explicit switch to keep running the target page after a
    # programmatic page change; the real browser keeps the destination page.
    app.switch_page("app_pages/movie.py").run()
    app.number_input(key="movie_rating_456").set_value(9).run()
    app.button(key="movie_mark_watched").click().run()
    assert not app.exception
    assert "as watched" in app.success[0].value
    details.assert_called_once_with(456)
    assert app.button(key="movie_add_to_watchlist").disabled
    app.button(key="movie_like").click().run()
    assert not app.exception
    assert app.button(key="movie_like").disabled

    connection = connect(app_database)
    try:
        entry = LibraryRepository(connection).get(456)
        assert entry.status == "watched"
        assert entry.rating == 9
        assert entry.liked is True
        assert connection.execute("SELECT COUNT(*) FROM library_events").fetchone()[0] == 2
    finally:
        connection.close()

    fresh = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    assert fresh.title[0].value == "Watched films"
    assert not fresh.subheader
    assert fresh.image[0].value == ["https://image.tmdb.org/t/p/w500/film.jpg"]
    assert "Pulp Fiction" in fresh.image[0].proto.imgs[0].alt
    assert fresh.image[0].proto.link == "/movie?id=456&from=watched"
    assert not fresh.button
    assert not fresh.dataframe
    assert not fresh.toggle
    assert not fresh.segmented_control
    fresh.text_input(key="watched_search").set_value("no match").run()
    assert not fresh.image
    fresh.text_input(key="watched_search").set_value("pulp").run()
    open_detail(fresh, 456)
    assert not fresh.exception
    assert fresh.image[0].value == [
        "https://image.tmdb.org/t/p/w500/film.jpg"
    ]
    details.assert_called_once()

    fresh.number_input(key="update_rating_value_456").set_value(7)
    fresh.button(key="save_rating").click().run()
    assert not fresh.exception
    assert fresh.metric[1].value == "7/10"
    connection = connect(app_database)
    try:
        assert LibraryRepository(connection).get(456).rating == 7
        assert connection.execute("SELECT COUNT(*) FROM library_events").fetchone()[0] == 3
    finally:
        connection.close()


def test_watched_and_watchlist_shelves_exclude_dismissed_films(app_database, monkeypatch):
    saved_entry(app_database, movie(1, "Alpha"), rating=4)
    saved_entry(
        app_database,
        movie(2, "Beta", poster_path=None),
        status="watchlist",
        rating=None,
    )
    saved_entry(app_database, movie(3, "Gamma"), rating=9, liked=True)
    saved_entry(app_database, movie(4, "Dismissed film"), status="dismissed", rating=None)
    fetch_poster = Mock()
    monkeypatch.setattr("src.film_bro.services.get_movie_poster_path", fetch_poster)

    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    assert not app.exception
    assert app.title[0].value == "Watched films"
    assert not app.subheader
    assert len(app.image) == 2
    assert [image.proto.link for image in app.image] == [
        "/movie?id=1&from=watched",
        "/movie?id=3&from=watched",
    ]
    footers = [html.value for html in app.html if 'class="film-card-footer"' in html.value]
    assert len(footers) == 2
    assert all("A director" in footer and "1994" in footer for footer in footers)
    assert "★</span>4" in footers[0]
    assert "♥" in footers[1] and "★</span>9" in footers[1]
    assert not app.button
    assert not app.toggle
    assert not app.dataframe
    assert not app.segmented_control
    fetch_poster.assert_not_called()

    app.session_state["movie_return_page"] = "app_pages/search.py"
    app.run()
    assert app.session_state["movie_return_page"] == "app_pages/library.py"

    app.selectbox(key="watched_sort").set_value("Your rating").run()
    assert [image.proto.link for image in app.image] == [
        "/movie?id=3&from=watched",
        "/movie?id=1&from=watched",
    ]

    app.switch_page("app_pages/watchlist.py").run()
    assert not app.exception
    assert app.title[0].value == "Watchlist"
    assert not app.subheader
    assert app.image[0].proto.link == "/movie?id=2&from=watchlist"
    assert "Beta" in app.image[0].proto.imgs[0].alt
    assert "image.tmdb.org" not in app.image[0].value[0]
    assert any(
        "★</span>8.5" in html.value
        for html in app.html
        if 'class="film-card-footer"' in html.value
    )
    assert app.session_state["movie_return_page"] == "app_pages/watchlist.py"
    app.text_input(key="watchlist_search").set_value("no match").run()
    assert not app.image
    assert "No films match" in app.info[0].value

    app.text_input(key="watchlist_search").set_value("Beta").run()
    app.query_params["from"] = "watchlist"
    open_detail(app, 2)
    assert app.page_link[0].value == "Back to watchlist"


def test_library_gallery_paginates_posters(app_database):
    connection = connect(app_database)
    try:
        initialize_database(connection)
        movie_repo = MovieRepository(connection)
        library_repo = LibraryRepository(connection)
        with connection:
            for movie_id in range(1, 14):
                film = movie(movie_id, f"Film {movie_id:02d}")
                movie_repo.save(film)
                library_repo.save(
                    LibraryEntry.from_flags(
                        film.id, watched=True, watchlist=False, rating=7
                    )
                )
    finally:
        connection.close()

    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    assert not app.exception
    assert len(app.image) == 12
    assert any("Showing 1–12 of 13 films" in caption.value for caption in app.caption)

    app.pagination(key="watched_page").set_value(2).run()
    assert not app.exception
    assert len(app.image) == 1
    assert "Film 13" in app.image[0].proto.imgs[0].alt
    app.text_input(key="watched_search").set_value("Film 01").run()
    assert not app.exception
    assert len(app.image) == 1
    assert "Film 01" in app.image[0].proto.imgs[0].alt


def test_recommendation_opens_detail_and_watchlist_can_become_watched(
    app_database, monkeypatch
):
    seed = movie(90, "Seed film")
    saved_entry(app_database, seed)
    candidate = RecoMovie(
        id=222,
        title="Suggested film",
        overview="A suggested film overview.",
        release_date="2001-05-01",
        vote_avg=7.26,
        vote_count=200,
        genre_ids={18},
        keyword_ids={10},
        poster_path="/suggested.jpg",
    )
    recommend = Mock(return_value=[Recommendation(candidate, 0.82, {})])
    details = Mock(return_value=movie(222, "Suggested film", "/suggested.jpg"))
    monkeypatch.setattr(
        "src.film_bro.recommendation.service.RecommendationService.recommend",
        recommend,
    )
    monkeypatch.setattr("src.film_bro.tmdb_client.movie_from_tmdb_id", details)

    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    app.switch_page("app_pages/recommendations.py").run()
    recommend.assert_not_called()
    app.button(key="generate_recommendations").click().run()
    assert not app.exception
    recommend.assert_called_once_with(limit=10, seed_limit=5)
    assert any("Suggested film (2001)" in heading.value for heading in app.subheader)
    assert any("Match: 82% · Community average: 7.3/10" in c.value for c in app.caption)

    app.button(key="recommendation_open_222_1").click().run()
    assert app.query_params["id"] == "222"
    assert app.title[0].value == "Suggested film"
    assert any("Directed by A director" in caption.value for caption in app.caption)
    details.assert_called_once_with(222)
    app.switch_page("app_pages/movie.py").run()
    app.button(key="movie_add_to_watchlist").click().run()
    assert not app.exception
    details.assert_called_once_with(222)
    assert app.button(key="movie_like").disabled is False
    app.button(key="movie_like").click().run()
    app.button(key="movie_mark_watched").click().run()
    assert not app.exception
    assert app.metric[1].value == "Not rated"

    connection = connect(app_database)
    try:
        entry = LibraryRepository(connection).get(222)
        assert entry.status == "watched"
        assert entry.rating is None
        assert entry.liked is True
        assert connection.execute("SELECT COUNT(*) FROM library_events").fetchone()[0] == 3
    finally:
        connection.close()


def test_direct_movie_link_loads_tmdb_once_until_saved(app_database, monkeypatch):
    unsaved = movie(321, "Direct link film")
    details = Mock(return_value=unsaved)
    monkeypatch.setattr("src.film_bro.tmdb_client.movie_from_tmdb_id", details)

    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    open_detail(app, 321)
    assert not app.exception
    assert app.title[0].value == "Direct link film"
    assert any("Directed by A director" in caption.value for caption in app.caption)
    details.assert_called_once_with(321)

    app.run()
    details.assert_called_once()
    app.button(key="movie_add_to_watchlist").click().run()
    assert not app.exception
    details.assert_called_once()
    connection = connect(app_database)
    try:
        assert LibraryRepository(connection).get(321).status == "watchlist"
    finally:
        connection.close()


@pytest.mark.parametrize("fetched_path", ["/old-film.jpg", ""])
def test_old_library_poster_is_fetched_once_on_detail(
    app_database, monkeypatch, fetched_path
):
    old_film = movie(789, "Old film", poster_path=None)
    saved_entry(app_database, old_film)
    fetch_poster = Mock(return_value=fetched_path)
    monkeypatch.setattr("src.film_bro.services.get_movie_poster_path", fetch_poster)

    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    open_detail(app, 789)
    assert not app.exception
    fetch_poster.assert_called_once_with(789)
    if fetched_path:
        assert app.image[0].value == [
            "https://image.tmdb.org/t/p/w500/old-film.jpg"
        ]
    else:
        assert not app.image

    fresh = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    open_detail(fresh, 789)
    assert not fresh.exception
    fetch_poster.assert_called_once()


def test_search_requires_a_title_and_handles_tmdb_failure(app_database, monkeypatch):
    search = Mock(side_effect=requests.ConnectionError("offline"))
    monkeypatch.setattr("src.film_bro.tmdb_client.search_tmbd_movies", search)
    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    app.switch_page("app_pages/search.py").run()
    app.button(key="search_submit").click().run()
    assert app.error[0].value == "Enter a film title to search."
    search.assert_not_called()

    app.text_input(key="search_query").set_value("Pulp Fiction")
    app.button(key="search_submit").click().run()
    assert "TMDB could not be reached" in app.error[0].value
    connection = connect(app_database)
    try:
        assert LibraryRepository(connection).list_all() == []
    finally:
        connection.close()


def test_recommendations_require_a_rated_film(app_database):
    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    app.switch_page("app_pages/recommendations.py").run()
    assert not app.exception
    assert "Rate at least one watched film" in app.info[0].value
    assert app.button(key="generate_recommendations").disabled
