from unittest.mock import Mock

from src.film_bro import tmdb_client


def test_search_returns_candidates_for_the_user_to_choose(monkeypatch):
    monkeypatch.setattr(tmdb_client, "TOKEN", "test-token")
    response = Mock()
    response.json.return_value = {
        "results": [
            {"id": 1, "title": "Example", "release_date": "1994-01-01"},
            {"id": 2, "title": "Example", "release_date": "2005-01-01"},
        ]
    }
    get = Mock(return_value=response)
    monkeypatch.setattr(tmdb_client.requests, "get", get)

    assert len(tmdb_client.search_tmbd_movies(" Example ", 1994)) == 2
    get.assert_called_once_with(
        url="https://api.themoviedb.org/3/search/movie",
        headers={"Authorization": "Bearer test-token", "accept": "application/json"},
        params={"query": "Example", "primary_release_year": "1994"},
        timeout=(5, 20),
    )
    assert tmdb_client.search_tmbd_movies(" ") == []


def test_fetch_poster_path_by_movie_id_with_one_request(monkeypatch):
    response = Mock()
    response.json.return_value = {"poster_path": "/film.jpg"}
    get = Mock(return_value=response)
    monkeypatch.setattr(tmdb_client.requests, "get", get)

    assert tmdb_client.get_movie_poster_path(123, token="test-token") == "/film.jpg"
    get.assert_called_once_with(
        url="https://api.themoviedb.org/3/movie/123",
        headers={"Authorization": "Bearer test-token", "accept": "application/json"},
        timeout=(5, 20),
    )
    response.raise_for_status.assert_called_once_with()
    assert tmdb_client.poster_url("/film.jpg") == (
        "https://image.tmdb.org/t/p/w500/film.jpg"
    )


def test_missing_tmdb_poster_is_recorded_as_empty(monkeypatch):
    response = Mock()
    response.json.return_value = {"poster_path": None}
    monkeypatch.setattr(tmdb_client.requests, "get", Mock(return_value=response))

    assert tmdb_client.get_movie_poster_path(123, token="test-token") == ""
    assert tmdb_client.poster_url("") is None
