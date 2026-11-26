from typing import Literal
from dataclasses import dataclass

from src.film_bro.models import Movie, LibraryEntry, Event

FeatureType = Literal["genre", "keyword", "actor", "director"]


@dataclass
class LibraryOverview:
    total_movies: int
    watchlist_count: int
    watched_count: int
    dismissed_count: int
    liked_count: int
    rejected_count: int
    rated_count: int
    average_rating: float | None


@dataclass
class RatingBucket:
    rating: int
    movie_count: int


@dataclass
class FeatureStatistics:
    feature_type: FeatureType
    feature_id: int
    name: str
    library_count: int
    watchlist_count: int
    watched_count: int
    dismissed_count: int
    liked_count: int
    rejected_count: int
    rated_count: int
    average_rating: float | None


@dataclass
class RatedMovieSummary:
    movie_id: int
    title: str
    year: int
    rating: int


@dataclass
class RecentActivity:
    event: Event
    movie: Movie


@dataclass
class FeaturePreference:
    feature_type: FeatureType
    feature_id: int
    name: str
    affinity: float
    confidence: float
    evidence_count: int
    average_rating: float


@dataclass
class PreferenceProfile:
    genres: list[str]
    keywords: list[str]
    actors: list[int] | list[str]  # actor id or name ??
    directors: list[int] | list[str]  # director id or name ??
    positive_movie_ids: list[int]
    negative_movie_ids: list[int]
    generated_at: float
