"""Test the recommendation package with SQLite fixtures and simulated TMDB."""
from threading import Barrier, Lock
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests

from src.film_bro.database import connect, initialize_database
from src.film_bro.insights.statistics_repository import StatisticsRepository
from src.film_bro.repositories import LibraryRepository


@pytest.fixture
def recommendation():
    from src.film_bro.recommendation import (
        Candidates, RecoMovie, RecommendationService, RecommendationsEngine,
        RecommendationWeights, enrich_candidate_keywords,
    )
    return SimpleNamespace(
        Candidates=Candidates, RecoMovie=RecoMovie,
        RecommendationService=RecommendationService,
        RecommendationsEngine=RecommendationsEngine,
        RecommendationWeights=RecommendationWeights,
        enrich_candidate_keywords=enrich_candidate_keywords, requests=requests,
    )


@pytest.fixture
def connection():
    connection = connect(":memory:")
    initialize_database(connection)
    with connection:
        connection.executemany(
            "INSERT INTO movies (id, title) VALUES (?, ?)",
            [(90, "Rated nine"), (91, "Rated seven"), (3, "In watchlist")],
        )
        connection.executemany(
            "INSERT INTO keywords (id, name) VALUES (?, ?)",
            [(10, "shared"), (20, "other")],
        )
        connection.executemany(
            "INSERT INTO movie_keywords (movie_id, keyword_id) VALUES (?, ?)",
            [(90, 10), (91, 10), (3, 20)],
        )
        connection.execute("INSERT INTO genres (id, name) VALUES (18, 'Drama')")
        connection.executemany(
            "INSERT INTO movie_genres (movie_id, genre_id) VALUES (?, 18)",
            [(90,), (91,)],
        )
        connection.executemany(
            "INSERT INTO library_entries (movie_id, status, rating) VALUES (?, ?, ?)",
            [(90, "watched", 9), (91, "watched", 7), (3, "watchlist", None)],
        )
    yield connection
    connection.close()


def item(movie_id, genres=(18,)):
    return {
        "id": movie_id, "title": f"Movie {movie_id}", "overview": "",
        "release_date": "2020-01-01", "vote_average": 8.0,
        "vote_count": 100, "genre_ids": list(genres),
        "poster_path": f"/poster-{movie_id}.jpg",
    }


def test_candidates_deduplicate_movies_and_count_distinct_seeds(recommendation):
    candidates = recommendation.Candidates.from_seeds({
        90: {"results": [item(1), item(1), item(2)]},
        91: {"results": [item(1)]},
        92: {"results": []},
    })
    assert [movie.id for movie in candidates.movies] == [1, 2]
    assert candidates.movies[0].poster_path == "/poster-1.jpg"
    assert candidates.counts == {1: 2, 2: 1}
    assert candidates.seed_ids == {90, 91, 92}
    assert candidates.genres == {18: {1, 2}}
    candidates.movies[0].keyword_ids = {10}
    candidates.movies[1].keyword_ids = {10, 20}
    assert candidates.keywords == {10: {1, 2}, 20: {2}}
    assert candidates.keyword_ids == {10, 20}
    assert recommendation.Candidates.from_tmdb(
        {"results": [item(7)]}, seed_id=90
    ).counts == {7: 1}


def test_enrichment_reuses_library_and_persistent_cache_and_limits_workers(
    recommendation, connection, tmp_path, monkeypatch
):
    candidates = recommendation.Candidates.from_tmdb(
        {"results": [item(i) for i in (1, 2, 3, 4, 5)]}, seed_id=90
    )
    cache_path = tmp_path / "keywords.db"
    calls = []
    barrier = Barrier(2)
    lock = Lock()
    active = 0
    peak = 0

    def get(url, **kwargs):
        nonlocal active, peak
        movie_id = int(url.split("/")[-2])
        with lock:
            calls.append(movie_id)
            active += 1
            peak = max(peak, active)
        barrier.wait(timeout=5)
        with lock:
            active -= 1
        keywords = [] if movie_id == 2 else [{"id": 10}]
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"keywords": keywords})

    monkeypatch.setattr(recommendation.requests, "get", get)
    recommendation.enrich_candidate_keywords(
        candidates, connection, "test-token", cache_path, max_workers=2
    )
    assert sorted(calls) == [1, 2, 4, 5]
    assert peak == 2
    assert candidates.movies[1].keyword_ids == set()
    assert candidates.movies[2].keyword_ids == {20}  # SQLite, sans HTTP

    fresh = recommendation.Candidates.from_tmdb(
        {"results": [item(i) for i in (1, 2, 3, 4, 5)]}, seed_id=90
    )
    monkeypatch.setattr(recommendation.requests, "get", Mock(side_effect=AssertionError("HTTP inattendu")))
    recommendation.enrich_candidate_keywords(fresh, connection, None, cache_path)
    assert [movie.keyword_ids for movie in fresh.movies] == [movie.keyword_ids for movie in candidates.movies]


def test_failed_enrichment_preserves_successes_and_retries_only_missing(
    recommendation, connection, tmp_path, monkeypatch
):
    candidates = recommendation.Candidates.from_tmdb(
        {"results": [item(1), item(2)]}, seed_id=90
    )
    cache_path = tmp_path / "keywords.db"

    def get(url, **kwargs):
        if url.endswith("/2/keywords"):
            raise requests.HTTPError("429")
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"keywords": []})

    monkeypatch.setattr(recommendation.requests, "get", get)
    with pytest.raises(RuntimeError, match="2"):
        recommendation.enrich_candidate_keywords(candidates, connection, "test-token", cache_path)
    assert candidates.movies[0].keyword_ids == set()
    assert candidates.movies[1].keyword_ids is None
    fresh = recommendation.Candidates.from_tmdb(
        {"results": [item(1), item(2)]}, seed_id=90
    )
    get = Mock(return_value=SimpleNamespace(
        raise_for_status=lambda: None, json=lambda: {"keywords": [{"id": 20}]}
    ))
    monkeypatch.setattr(recommendation.requests, "get", get)
    recommendation.enrich_candidate_keywords(fresh, connection, "test-token", cache_path)
    assert get.call_count == 1
    assert get.call_args.kwargs["url"].endswith("/2/keywords")


def test_engine_batches_statistics_and_combines_five_signals(recommendation, connection):
    candidates = recommendation.Candidates.from_seeds({
        90: {"results": [item(1), item(2), item(3), item(90)]},
        91: {"results": [item(1), item(3)]},
    })
    for movie in candidates.movies:
        movie.keyword_ids = {10, 999}
    stats = Mock(wraps=StatisticsRepository(connection))
    library = Mock(wraps=LibraryRepository(connection))
    engine = recommendation.RecommendationsEngine(stats, library)
    details = engine.score_details(candidates)
    assert 90 not in details  # Déjà vu
    assert details[1]["keywords"] == pytest.approx(0.65)
    assert details[1]["genres"] == pytest.approx(0.8)
    assert details[1]["tmdb_frequency"] == 1
    assert details[2]["tmdb_frequency"] == 0.5
    assert details[3]["watchlist"] == 1
    assert details[1]["score"] == pytest.approx(0.3 * 0.65 + 0.25 * 0.8 + 0.1 * 0.8 + 0.25)
    assert details[3]["score"] > details[1]["score"] > details[2]["score"]
    stats.keyword_statistics_by_ids.assert_called_once_with([10, 999])
    stats.genre_statistics_by_ids.assert_called_once_with([18])
    library.list_all.assert_called_once_with()
    assert list(engine.candidates_scores(candidates)) == [3, 1, 2]


def test_engine_handles_missing_keywords_and_empty_candidates(recommendation, connection):
    engine = recommendation.RecommendationsEngine(
        StatisticsRepository(connection), LibraryRepository(connection)
    )
    candidates = recommendation.Candidates.from_tmdb({"results": [item(1)]}, seed_id=90)
    with pytest.raises(ValueError, match="Enrichis"):
        engine.candidates_scores(candidates)
    assert engine.candidates_scores(recommendation.Candidates.from_seeds({})) == {}
    engine = recommendation.RecommendationsEngine(
        StatisticsRepository(connection), LibraryRepository(connection),
        recommendation.RecommendationWeights(keywords_weight=0),
    )
    assert 1 in engine.candidates_scores(candidates)


def test_service_pipeline_uses_cache_and_keeps_library_read_only(
    recommendation, connection, tmp_path, monkeypatch
):
    recommendation_requests = []
    keyword_requests = []

    class Session:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, url, **kwargs):
            recommendation_requests.append(url)
            return SimpleNamespace(
                raise_for_status=lambda: None,
                json=lambda: {"results": [item(i) for i in (1, 2, 3, 90, 91)]},
            )

    def get(url, **kwargs):
        keyword_requests.append(url)
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"keywords": [{"id": 10}]},
        )

    monkeypatch.setattr(requests, "Session", Session)
    monkeypatch.setattr(requests, "get", get)
    service = recommendation.RecommendationService(
        connection, token="test-token", cache_path=tmp_path / "keywords.db",
    )
    connection.execute("PRAGMA query_only=ON")
    for _ in range(2):
        results = service.recommend(limit=10, seed_limit=5)
        assert {result.movie.id for result in results} == {1, 2, 3}
        assert [result.movie.id for result in results] == [3, 1, 2]
        assert all("score" not in result.signals for result in results)
        assert all(0 <= result.score <= 1 for result in results)
    assert len(recommendation_requests) == 4  # Deux seeds à chaque lancement.
    assert len(keyword_requests) == 2  # Aucun nouvel appel au second lancement.
    assert all("/90/" not in url and "/91/" not in url for url in keyword_requests)
    assert connection.execute("SELECT COUNT(*) FROM library_entries").fetchone()[0] == 3


def test_service_rejects_missing_ratings_before_contacting_tmdb(
    recommendation, connection, tmp_path, monkeypatch
):
    with connection:
        connection.execute("UPDATE library_entries SET rating = NULL")
    session = Mock(side_effect=AssertionError("HTTP inattendu"))
    monkeypatch.setattr(requests, "Session", session)
    service = recommendation.RecommendationService(
        connection, cache_path=tmp_path / "keywords.db"
    )
    with pytest.raises(ValueError, match="Note quelques films"):
        service.recommend()
    assert service.recommend(limit=0) == []
    session.assert_not_called()


def test_service_skips_keyword_http_when_weight_is_zero(
    recommendation, connection, tmp_path, monkeypatch
):
    cache_path = tmp_path / "keywords.db"
    service = recommendation.RecommendationService(
        connection,
        weights=recommendation.RecommendationWeights(keywords_weight=0),
        cache_path=cache_path,
    )
    candidates = recommendation.Candidates.from_tmdb(
        {"results": [item(1)]}, seed_id=90
    )
    monkeypatch.setattr(service, "collect_candidates", Mock(return_value=candidates))
    get = Mock(side_effect=AssertionError("HTTP inattendu"))
    monkeypatch.setattr(requests, "get", get)
    assert service.recommend()[0].movie.id == 1
    get.assert_not_called()
    assert not cache_path.exists()
