from src.film_bro.database import connect, initialize_database
from src.film_bro.insights.statistics_repository import StatisticsRepository


def test_keyword_statistics_by_ids_filters_and_aggregates_ratings():
    connection = connect(":memory:")
    try:
        initialize_database(connection)
        with connection:
            connection.executemany(
                "INSERT INTO movies (id, title) VALUES (?, ?)",
                [(1, "First"), (2, "Second"), (3, "Third")],
            )
            connection.executemany(
                "INSERT INTO keywords (id, name) VALUES (?, ?)",
                [(10, "shared"), (20, "other"), (30, "unrated")],
            )
            connection.executemany(
                "INSERT INTO movie_keywords (movie_id, keyword_id) VALUES (?, ?)",
                [(1, 10), (2, 10), (2, 20), (3, 30)],
            )
            connection.executemany(
                "INSERT INTO library_entries (movie_id, status, rating) VALUES (?, ?, ?)",
                [(1, "watched", 9), (2, "watched", 7), (3, "watchlist", None)],
            )

        repository = StatisticsRepository(connection)
        results = repository.keyword_statistics_by_ids([10, 30, 999])

        assert [stat.feature_id for stat in results] == [10, 30]
        assert (results[0].library_count, results[0].rated_count, results[0].average_rating) == (2, 2, 8.0)
        assert (results[1].library_count, results[1].rated_count, results[1].average_rating) == (1, 0, None)
        assert repository.keyword_statistics_by_ids([]) == []
        assert len(repository.keyword_statistics()) == 3
    finally:
        connection.close()
