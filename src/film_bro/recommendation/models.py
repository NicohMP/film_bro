"""Lightweight movie data, recommendation weights and ranked results."""
from dataclasses import dataclass
from math import isfinite


@dataclass
class RecoMovie:
    id: int
    title: str
    overview: str
    release_date: str
    vote_avg: float | None
    vote_count: int
    genre_ids: set[int]
    # None = pas encore chargés ; set() = chargés, aucun keyword.
    keyword_ids: set[int] | None = None
    poster_path: str | None = None

    @classmethod
    def from_tmdb_reco(cls, data: dict) -> "RecoMovie":
        return cls(
            id=data["id"],
            title=data["title"],
            overview=data.get("overview", ""),
            release_date=data.get("release_date", ""),
            vote_avg=data.get("vote_average"),
            vote_count=data.get("vote_count", 0),
            genre_ids=set(data["genre_ids"]),
            poster_path=data.get("poster_path"),
        )


@dataclass(frozen=True)
class RecommendationWeights:
    keywords_weight: float = 0.30
    genres_weight: float = 0.25
    rating_weight: float = 0.10
    tmdb_frequence: float = 0.25
    watchlist_weight: float = 0.10

    def __post_init__(self):
        values = vars(self).values()
        if any(not isfinite(value) or value < 0 for value in values):
            raise ValueError("Les poids doivent être finis et positifs ou nuls")
        if sum(vars(self).values()) == 0:
            raise ValueError("Au moins un poids doit être strictement positif")


@dataclass(frozen=True)
class Recommendation:
    movie: RecoMovie
    score: float
    signals: dict[str, float]
