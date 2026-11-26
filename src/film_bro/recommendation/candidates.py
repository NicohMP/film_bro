"""Deduplicated candidates and their source movies."""

from dataclasses import dataclass

from .models import RecoMovie


@dataclass
class Candidates:
    movies: list[RecoMovie]
    # Un film compte au plus une fois par seed, même avec des doublons.
    sources: dict[int, set[int]]
    seed_ids: set[int]

    @classmethod
    def from_tmdb(cls, data: dict, seed_id: int) -> "Candidates":
        return cls.from_seeds({seed_id: data})

    @classmethod
    def from_seeds(
        cls,
        responses: dict[int, dict],
        excluded_movie_ids: set[int] | None = None,
    ) -> "Candidates":
        excluded_movie_ids = excluded_movie_ids or set()
        movies_by_id = {}
        sources = {}

        for seed_id, data in responses.items():
            for item in data["results"]:
                if item["id"] in excluded_movie_ids:
                    continue
                movie = RecoMovie.from_tmdb_reco(item)
                movies_by_id.setdefault(movie.id, movie)
                sources.setdefault(movie.id, set()).add(seed_id)
        return cls(list(movies_by_id.values()), sources, set(responses))

    @property
    def counts(self) -> dict[int, int]:
        return {movie_id: len(seeds) for movie_id, seeds in self.sources.items()}

    @property
    def keywords(self) -> dict[int, set[int]]:
        """Index keyword_id -> movie_ids, pour les keywords déjà chargés."""
        index = {}
        for movie in self.movies:
            for keyword_id in movie.keyword_ids or set():
                index.setdefault(keyword_id, set()).add(movie.id)
        return index

    @property
    def genres(self) -> dict[int, set[int]]:
        index = {}
        for movie in self.movies:
            for genre_id in movie.genre_ids:
                index.setdefault(genre_id, set()).add(movie.id)
        return index

    @property
    def keyword_ids(self) -> set[int]:
        return set(self.keywords)

    @property
    def genre_ids(self) -> set[int]:
        return set(self.genres)
