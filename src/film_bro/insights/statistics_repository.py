import sqlite3
from src.film_bro.insights.models import (
    FeatureStatistics,
    LibraryOverview,
    RatedMovieSummary,
    RatingBucket,
)


class StatisticsRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def overview(self) -> LibraryOverview:
        row = self.connection.execute("""
            SELECT
                COUNT(*) AS total_movies,
                COALESCE(SUM(status = 'watchlist'), 0) AS watchlist_count,
                COALESCE(SUM(status = 'watched'), 0) AS watched_count,
                COALESCE(SUM(status = 'dismissed'), 0) AS dismissed_count,
                COALESCE(SUM(liked IS TRUE), 0) AS liked_count,
                COALESCE(SUM(rejected IS TRUE), 0) AS rejected_count,
                COUNT(rating) AS rated_count,
                AVG(rating) AS average_rating
            FROM library_entries
            """).fetchone()

        return LibraryOverview(
            total_movies=row["total_movies"],
            watchlist_count=row["watchlist_count"],
            watched_count=row["watched_count"],
            dismissed_count=row["dismissed_count"],
            liked_count=row["liked_count"],
            rejected_count=row["rejected_count"],
            rated_count=row["rated_count"],
            average_rating=row["average_rating"],
        )

    def rating_distribution(self) -> list[RatingBucket]:
        ratings = self.connection.execute("""
        SELECT rating, COUNT(*) AS film_count FROM library_entries
        GROUP BY COALESCE(rating,0)
        ORDER BY rating
        """).fetchall()
        return [RatingBucket(it[0], it[1]) for it in ratings]

    def top_rated_movies(self, limit=20) -> list[RatedMovieSummary]:
        rows = self.connection.execute(
            """
            SELECT movies.id, movies.title,movies.release_date,library_entries.rating
                FROM library_entries
                JOIN movies ON movies.id = library_entries.movie_id
                WHERE library_entries.rating IS NOT NULL
                ORDER BY library_entries.rating DESC
                LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [
            RatedMovieSummary(
                movie_id=row["id"],
                title=row["title"],
                year=row["release_date"],
                rating=row["rating"],
            )
            for row in rows
        ]

    def genre_statistics(self) -> list[FeatureStatistics]:
        """Returns statistics on genresin the db"""
        rows = self.connection.execute("""
            SELECT
                genres.id AS feature_id,
                genres.name AS name,
                COUNT(*) AS library_count,
                SUM(library_entries.status = 'watchlist') AS watchlist_count,
                SUM(library_entries.status = 'watched') AS watched_count,
                SUM(library_entries.status = 'dismissed') AS dismissed_count,
                SUM(library_entries.liked IS TRUE) AS liked_count,
                SUM(library_entries.rejected IS TRUE) AS rejected_count,
                COUNT(library_entries.rating) AS rated_count,
                AVG(library_entries.rating) AS average_rating
            FROM library_entries
            JOIN movie_genres
                ON movie_genres.movie_id = library_entries.movie_id
            JOIN genres
                ON genres.id = movie_genres.genre_id
            GROUP BY genres.id, genres.name
            ORDER BY genres.name
            """).fetchall()

        return [
            FeatureStatistics(
                feature_type="genre",
                feature_id=row["feature_id"],
                name=row["name"],
                library_count=row["library_count"],
                watchlist_count=row["watchlist_count"],
                watched_count=row["watched_count"],
                dismissed_count=row["dismissed_count"],
                liked_count=row["liked_count"],
                rejected_count=row["rejected_count"],
                rated_count=row["rated_count"],
                average_rating=row["average_rating"],
            )
            for row in rows
        ]

    def keyword_statistics(self) -> list[FeatureStatistics]:
        rows = self.connection.execute("""
            SELECT
                keywords.id AS feature_id,
                keywords.name AS name,
                COUNT(*) AS library_count,
                SUM(library_entries.status = 'watchlist') AS watchlist_count,
                SUM(library_entries.status = 'watched') AS watched_count,
                SUM(library_entries.status = 'dismissed') AS dismissed_count,
                SUM(library_entries.liked IS TRUE) AS liked_count,
                SUM(library_entries.rejected IS TRUE) AS rejected_count,
                COUNT(library_entries.rating) AS rated_count,
                AVG(library_entries.rating) AS average_rating
            FROM library_entries
            JOIN movie_keywords
                ON movie_keywords.movie_id = library_entries.movie_id
            JOIN keywords
                ON keywords.id = movie_keywords.keyword_id
            GROUP BY keywords.id, keywords.name
            ORDER BY keywords.name
            """).fetchall()

        return [
            FeatureStatistics(
                feature_type="keyword",
                feature_id=row["feature_id"],
                name=row["name"],
                library_count=row["library_count"],
                watchlist_count=row["watchlist_count"],
                watched_count=row["watched_count"],
                dismissed_count=row["dismissed_count"],
                liked_count=row["liked_count"],
                rejected_count=row["rejected_count"],
                rated_count=row["rated_count"],
                average_rating=row["average_rating"],
            )
            for row in rows
        ]

    def keyword_statistics_by_ids(self, kw_ids: list[int]) -> list[FeatureStatistics]:
        if not kw_ids:
            return []

        placeholders = ", ".join(
            "?" for _ in kw_ids
        )  # add as many placehodler "?" as necessary in SQL request
        rows = self.connection.execute(
            f"""
                    SELECT
                        keywords.id AS feature_id,
                        keywords.name AS name,
                        COUNT(*) AS library_count,
                        SUM(library_entries.status = 'watchlist') AS watchlist_count,
                        SUM(library_entries.status = 'watched') AS watched_count,
                        SUM(library_entries.status = 'dismissed') AS dismissed_count,
                        SUM(library_entries.liked IS TRUE) AS liked_count,
                        SUM(library_entries.rejected IS TRUE) AS rejected_count,
                        COUNT(library_entries.rating) AS rated_count,
                        AVG(library_entries.rating) AS average_rating
                    FROM library_entries
                    JOIN movie_keywords
                        ON movie_keywords.movie_id = library_entries.movie_id
                    JOIN keywords
                        ON keywords.id = movie_keywords.keyword_id
                    WHERE movie_keywords.keyword_id IN ({placeholders})
                    GROUP BY keywords.id, keywords.name
                    ORDER BY keywords.name
                    """,
            tuple(kw_ids),
        ).fetchall()

        return [
            FeatureStatistics(
                feature_type="keyword",
                feature_id=row["feature_id"],
                name=row["name"],
                library_count=row["library_count"],
                watchlist_count=row["watchlist_count"],
                watched_count=row["watched_count"],
                dismissed_count=row["dismissed_count"],
                liked_count=row["liked_count"],
                rejected_count=row["rejected_count"],
                rated_count=row["rated_count"],
                average_rating=row["average_rating"],
            )
            for row in rows
        ]

    def genre_statistics_by_ids(self, genre_ids: list[int]) -> list[FeatureStatistics]:
        if not genre_ids:
            return []

        placeholders = ", ".join(
            "?" for _ in genre_ids
        )  # add as many placehodler "?" as necessary in SQL request
        rows = self.connection.execute(
            f"""
                    SELECT
                        genres.id AS feature_id,
                        genres.name AS name,
                        COUNT(*) AS library_count,
                        SUM(library_entries.status = 'watchlist') AS watchlist_count,
                        SUM(library_entries.status = 'watched') AS watched_count,
                        SUM(library_entries.status = 'dismissed') AS dismissed_count,
                        SUM(library_entries.liked IS TRUE) AS liked_count,
                        SUM(library_entries.rejected IS TRUE) AS rejected_count,
                        COUNT(library_entries.rating) AS rated_count,
                        AVG(library_entries.rating) AS average_rating
                    FROM library_entries
                    JOIN movie_genres
                        ON movie_genres.movie_id = library_entries.movie_id
                    JOIN genres
                        ON genres.id = movie_genres.genre_id
                    WHERE movie_genres.genre_id IN ({placeholders})
                    GROUP BY genres.id, genres.name
                    ORDER BY genres.name
                    """,
            tuple(genre_ids),
        ).fetchall()

        return [
            FeatureStatistics(
                feature_type="genre",
                feature_id=row["feature_id"],
                name=row["name"],
                library_count=row["library_count"],
                watchlist_count=row["watchlist_count"],
                watched_count=row["watched_count"],
                dismissed_count=row["dismissed_count"],
                liked_count=row["liked_count"],
                rejected_count=row["rejected_count"],
                rated_count=row["rated_count"],
                average_rating=row["average_rating"],
            )
            for row in rows
        ]
