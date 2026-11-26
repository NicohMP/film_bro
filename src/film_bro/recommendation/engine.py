"""Compute feature scores once, then rank all candidates."""

from statistics import fmean

from ..insights.models import FeatureStatistics
from ..insights.statistics_repository import StatisticsRepository
from ..repositories import LibraryRepository
from .candidates import Candidates
from .models import RecommendationWeights


class RecommendationsEngine:
    """Classe les candidats avec cinq signaux normalisés entre 0 et 1.

    Une caractéristique sans note connue reçoit un score neutre de 0.5.
    Les scores de caractéristiques sont recalculés à chaque lancement pour
    tenir compte des nouvelles notes, puis réutilisés pour tous les films.
    """

    def __init__(
        self,
        stat_repo: StatisticsRepository,
        library_repo: LibraryRepository,
        weights: RecommendationWeights = RecommendationWeights(),
    ) -> None:
        self.stat_repo = stat_repo
        self.library_repo = library_repo
        self.weights = weights

    @staticmethod
    def _feature_scores(
        ids: set[int], stats: list[FeatureStatistics]
    ) -> dict[int, float]:
        scores = dict.fromkeys(ids, 0.5)
        for stat in stats:
            if stat.average_rating is not None:
                scores[stat.feature_id] = stat.average_rating / 10
        return scores

    def keywords_scores(self, candidates: Candidates) -> dict[int, float]:
        """keyword_id -> score personnel, chargé en une requête groupée."""
        ids = candidates.keyword_ids
        stats = self.stat_repo.keyword_statistics_by_ids(sorted(ids)) if ids else []
        return self._feature_scores(ids, stats)

    def genres_scores(self, candidates: Candidates) -> dict[int, float]:
        """genre_id -> score personnel, chargé en une requête groupée."""
        ids = candidates.genre_ids
        stats = self.stat_repo.genre_statistics_by_ids(sorted(ids)) if ids else []
        return self._feature_scores(ids, stats)

    def score_details(self, candidates: Candidates) -> dict[int, dict[str, float]]:
        if not candidates.movies:
            return {}
        if not candidates.seed_ids:
            raise ValueError("Les candidats doivent avoir au moins une seed")
        if self.weights.keywords_weight > 0 and any(
            movie.keyword_ids is None for movie in candidates.movies
        ):
            raise ValueError("Enrichis les keywords avant de calculer les scores")

        keyword_scores = (
            self.keywords_scores(candidates) if self.weights.keywords_weight else {}
        )
        genre_scores = (
            self.genres_scores(candidates) if self.weights.genres_weight else {}
        )

        entries = self.library_repo.list_all()
        excluded = {
            entry.movie_id
            for entry in entries
            if entry.status in {"watched", "dismissed"}
        }
        watchlist = {entry.movie_id for entry in entries if entry.status == "watchlist"}

        counts = candidates.counts

        total_weight = sum(vars(self.weights).values())
        weights = self.weights
        details = {}

        for movie in candidates.movies:
            if movie.id in excluded:
                continue
            signals = {
                "keywords": (
                    fmean(keyword_scores.get(k, 0.5) for k in movie.keyword_ids)
                    if movie.keyword_ids
                    else 0.5
                ),
                "genres": (
                    fmean(genre_scores.get(g, 0.5) for g in movie.genre_ids)
                    if movie.genre_ids
                    else 0.5
                ),
                "rating": (
                    movie.vote_avg / 10
                    if movie.vote_count > 0 and movie.vote_avg is not None
                    else 0.5
                ),
                "tmdb_frequency": counts.get(movie.id, 0) / len(candidates.seed_ids),
                "watchlist": float(movie.id in watchlist),
            }
            # Compute final score
            signals["score"] = (
                weights.keywords_weight * signals["keywords"]
                + weights.genres_weight * signals["genres"]
                + weights.rating_weight * signals["rating"]
                + weights.tmdb_frequence * signals["tmdb_frequency"]
                + weights.watchlist_weight * signals["watchlist"]
            ) / total_weight
            details[movie.id] = signals
        return details

    def candidates_scores(self, candidates: Candidates) -> dict[int, float]:
        """movie_id -> score, dans l'ordre décroissant (puis ID à égalité)."""
        details = self.score_details(candidates)
        ranked = sorted(
            details, key=lambda movie_id: (-details[movie_id]["score"], movie_id)
        )
        return {movie_id: details[movie_id]["score"] for movie_id in ranked}
