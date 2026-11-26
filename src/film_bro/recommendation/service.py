"""Collect, enrich and rank movies from a personal library."""
import sqlite3
from pathlib import Path

import requests

from .. import tmdb_client
from ..insights.statistics_repository import StatisticsRepository
from ..repositories import LibraryRepository
from .candidates import Candidates
from .engine import RecommendationsEngine
from .enrichment import DEFAULT_KEYWORD_CACHE_PATH, enrich_candidate_keywords
from .models import Recommendation, RecommendationWeights


class RecommendationService:
    def __init__(
        self,
        connection: sqlite3.Connection,
        weights: RecommendationWeights = RecommendationWeights(),
        *,
        token: str | None = None,
        cache_path: str | Path = DEFAULT_KEYWORD_CACHE_PATH,
        max_workers: int = 4,
    ) -> None:
        if not 1 <= max_workers <= 8:
            raise ValueError("max_workers doit être compris entre 1 et 8")
        self.connection = connection
        self.token = token
        self.cache_path = Path(cache_path)
        self.max_workers = max_workers
        self.stat_repo = StatisticsRepository(connection)
        self.library_repo = LibraryRepository(connection)
        self.engine = RecommendationsEngine(self.stat_repo, self.library_repo, weights)

    def collect_candidates(
        self, seed_limit: int = 5, *, language: str = "en-US"
    ) -> Candidates:
        """Fetch one recommendation page per seed and exclude seen/rejected films."""
        if seed_limit < 1:
            raise ValueError("seed_limit doit être strictement positif")
        seed_ids = [movie.movie_id for movie in self.stat_repo.top_rated_movies(seed_limit)]
        if not seed_ids:
            raise ValueError("Note quelques films vus avant de lancer les recommandations.")

        excluded = {
            entry.movie_id
            for entry in self.library_repo.list_all()
            if entry.status in {"watched", "dismissed"}
        }
        with requests.Session() as session:
            responses = {
                seed_id: tmdb_client.get_recommendations_from_movie(
                    seed_id, language=language, token=self.token, session=session
                )
                for seed_id in seed_ids
            }
        return Candidates.from_seeds(responses, excluded)

    def recommend(
        self,
        limit: int = 10,
        *,
        seed_limit: int = 5,
        language: str = "en-US",
        refresh_keywords: bool = False,
    ) -> list[Recommendation]:
        """Return ranked results and score details without changing the library.

        Only keywords are cached across runs. Library statistics are refreshed
        each time so that new personal ratings affect the next ranking.
        """
        if limit < 0:
            raise ValueError("limit doit être positif ou nul")
        if seed_limit < 1:
            raise ValueError("seed_limit doit être strictement positif")
        if limit == 0:
            return []

        candidates = self.collect_candidates(seed_limit, language=language)
        if self.engine.weights.keywords_weight > 0:
            enrich_candidate_keywords(
                candidates,
                connection=self.connection,
                token=self.token,
                cache_path=self.cache_path,
                max_workers=self.max_workers,
                refresh=refresh_keywords,
            )
        details = self.engine.score_details(candidates)
        movies_by_id = {movie.id: movie for movie in candidates.movies}
        ranked_ids = sorted(
            details, key=lambda movie_id: (-details[movie_id]["score"], movie_id)
        )
        return [
            Recommendation(
                movie=movies_by_id[movie_id],
                score=details[movie_id]["score"],
                signals={key: value for key, value in details[movie_id].items() if key != "score"},
            )
            for movie_id in ranked_ids[:limit]
        ]
