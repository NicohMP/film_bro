import csv
from io import BytesIO, StringIO
from zipfile import ZipFile

import pytest

from src.film_bro import import_letterboxd as importer
from src.film_bro.database import connect, initialize_database
from src.film_bro.models import Director, LibraryEntry, Movie
from src.film_bro.repositories import LibraryRepository, MovieRepository


def _movie(movie_id: int, title: str) -> Movie:
    return Movie(
        id=movie_id,
        title=title,
        overview="Test movie",
        release_date="1980-01-01",
        genres=[],
        keywords=[],
        cast=[],
        director=Director(id=1000 + movie_id, name="Test Director"),
        vote_avg=7.0,
        vote_count=10,
    )


def _write_csv(path, columns, rows):
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        writer.writerows(rows)


def _zip_export(*, watched=None, watchlist=None, ratings=None, omit=()):
    tables = {
        "ratings": (
            ["Letterboxd URI", "Rating"],
            ratings if ratings is not None else [["boxd:watched", 4.5]],
        ),
        "watched": (
            ["Name", "Year", "Letterboxd URI"],
            watched if watched is not None else [["Watched film", 2020, "boxd:watched"]],
        ),
        "watchlist": (
            ["Name", "Year", "Letterboxd URI"],
            watchlist
            if watchlist is not None
            else [["Saved film", 2021, "boxd:saved"]],
        ),
    }
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, (columns, rows) in tables.items():
            if name in omit:
                continue
            csv_buffer = StringIO()
            writer = csv.writer(csv_buffer)
            writer.writerow(columns)
            writer.writerows(rows)
            archive.writestr(
                f"letterboxd-user-2026-11-17-12-05-utc/{name}.csv",
                csv_buffer.getvalue(),
            )
        archive.writestr("letterboxd-user-2026-11-17-12-05-utc/diary.csv", "ignored")
    buffer.seek(0)
    return buffer


def test_import_initializes_a_new_default_database(tmp_path, monkeypatch):
    database_path = tmp_path / "film_bro.db"
    data = importer.load_letterboxd_zip(_zip_export(watchlist=[]))
    monkeypatch.setattr(importer, "connect", lambda: connect(database_path))
    monkeypatch.setattr(importer, "fetch_tmbd_id", lambda title, year: 1)
    monkeypatch.setattr(
        importer, "movie_from_tmdb_id", lambda movie_id: _movie(movie_id, "Watched film")
    )

    result = importer.import_letterboxd_data(data=data)

    assert result.watched_added == 1
    connection = connect(database_path)
    try:
        assert LibraryRepository(connection).get(1).rating == 9
    finally:
        connection.close()


def test_import_preserves_existing_edits_and_is_safe_to_rerun(tmp_path, monkeypatch):
    folder = tmp_path / "letterboxd-user-2026-11-17-12-05-utc"
    folder.mkdir()
    _write_csv(
        folder / "ratings.csv",
        ["Letterboxd URI", "Rating"],
        [["boxd:existing", 2.0], ["boxd:new-rated", 4.5]],
    )
    _write_csv(
        folder / "watched.csv",
        ["Name", "Year", "Letterboxd URI"],
        [
            ["Existing Rated", 2020, "boxd:existing"],
            ["The Shining", 1980, "boxd:shining"],
            ["New Rated", 2021, "boxd:new-rated"],
        ],
    )
    _write_csv(
        folder / "watchlist.csv",
        ["Name", "Year", "Letterboxd URI"],
        [
            ["The Shining", 1980, "boxd:shining"],
            ["New Watchlist", 2022, "boxd:new-watchlist"],
            ["Previous Watched", 2019, "boxd:previous-watched"],
        ],
    )
    monkeypatch.setattr(importer, "ROOT", tmp_path)

    ids = {
        "Existing Rated": 1,
        "The Shining": 2,
        "New Rated": 3,
        "New Watchlist": 4,
        "Previous Watched": 5,
    }
    details_fetched = []
    monkeypatch.setattr(importer, "fetch_tmbd_id", lambda title, year: ids[title])

    def fetch_details(movie_id):
        details_fetched.append(movie_id)
        return _movie(movie_id, next(title for title, id_ in ids.items() if id_ == movie_id))

    monkeypatch.setattr(importer, "movie_from_tmdb_id", fetch_details)

    connection = connect(tmp_path / "test.db")
    initialize_database(connection)
    movie_repo = MovieRepository(connection)
    library_repo = LibraryRepository(connection)
    with connection:
        for movie_id, title in (
            (1, "Existing Rated"),
            (2, "The Shining"),
            (5, "Previous Watched"),
        ):
            movie_repo.save(_movie(movie_id, title))
        library_repo.save(LibraryEntry(1, "watched", True, False, 9))
        library_repo.save(LibraryEntry(2, "watchlist", True, False, None))
        library_repo.save(LibraryEntry(5, "watched", False, False, 7))

    importer.import_letterboxd_data(connection)

    assert library_repo.get(1) == LibraryEntry(1, "watched", True, False, 9)
    assert library_repo.get(2) == LibraryEntry(2, "watched", True, False, None)
    assert library_repo.get(3) == LibraryEntry(3, "watched", None, None, 9)
    assert library_repo.get(4) == LibraryEntry(4, "watchlist", None, None, None)
    assert library_repo.get(5) == LibraryEntry(5, "watched", False, False, 7)
    assert details_fetched == [3, 4]
    event_count = connection.execute("SELECT COUNT(*) FROM library_events").fetchone()[0]
    assert event_count == 3

    importer.import_letterboxd_data(connection)

    assert connection.execute("SELECT COUNT(*) FROM library_events").fetchone()[0] == event_count
    assert details_fetched == [3, 4]
    assert library_repo.get(1).rating == 9
    assert library_repo.get(2).status == "watched"
    connection.close()


def test_uploaded_zip_uses_existing_import_logic(tmp_path, monkeypatch):
    export = importer.load_letterboxd_zip(
        _zip_export(
            watched=[["Watched film", 2020, "boxd:watched"]],
            watchlist=[
                ["Watched film", 2020, "boxd:watched"],
                ["Saved film", 2021, "boxd:saved"],
            ],
        )
    )
    assert len(export.watched) == 1
    assert len(export.watchlist) == 1
    assert export.rated_count == 1

    ids = {"Watched film": 10, "Saved film": 11}
    monkeypatch.setattr(importer, "fetch_tmbd_id", lambda title, year: ids[title])
    monkeypatch.setattr(
        importer,
        "movie_from_tmdb_id",
        lambda movie_id: _movie(movie_id, next(title for title, id_ in ids.items() if id_ == movie_id)),
    )
    connection = connect(tmp_path / "uploaded.db")
    initialize_database(connection)
    progress = []
    result = importer.import_letterboxd_data(
        connection, data=export, on_progress=lambda done, total: progress.append((done, total))
    )
    assert result == importer.ImportResult(1, 1, 0, 0, ())
    assert progress == [(1, 2), (2, 2)]
    assert LibraryRepository(connection).get(10).rating == 9
    assert LibraryRepository(connection).get(11).status == "watchlist"

    rerun = importer.import_letterboxd_data(connection, data=export)
    assert rerun == importer.ImportResult(0, 0, 0, 2, ())
    assert connection.execute("SELECT COUNT(*) FROM library_events").fetchone()[0] == 2
    connection.close()


@pytest.mark.parametrize(
    ("archive", "message"),
    [
        (BytesIO(b"not a ZIP"), "valid Letterboxd ZIP"),
        (_zip_export(omit=("watchlist",)), "missing watchlist.csv"),
        (_zip_export(ratings=[["boxd:watched", 6]]), "invalid star rating"),
    ],
)
def test_uploaded_zip_rejects_invalid_exports_before_import(archive, message):
    with pytest.raises(ValueError, match=message):
        importer.load_letterboxd_zip(archive)
