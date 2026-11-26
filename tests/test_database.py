from src.film_bro.database import connect, initialize_database


def test_initialize_database_migrates_existing_movies_without_losing_data(tmp_path):
    path = tmp_path / "older.db"
    connection = connect(path)
    try:
        connection.execute(
            """CREATE TABLE movies (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                overview TEXT NOT NULL DEFAULT '',
                release_date TEXT,
                fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        connection.execute("INSERT INTO movies (id, title) VALUES (12, 'Existing film')")
        connection.commit()

        initialize_database(connection)
        initialize_database(connection)

        columns = {row[1] for row in connection.execute("PRAGMA table_info(movies)")}
        assert {"vote_avg", "vote_count", "poster_path"} <= columns
        assert tuple(
            connection.execute(
                "SELECT title, poster_path FROM movies WHERE id = 12"
            ).fetchone()
        ) == ("Existing film", None)
    finally:
        connection.close()
