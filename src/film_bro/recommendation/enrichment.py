"""Reuse local keywords, then enrich missing candidates with bounded HTTP calls."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

from .. import tmdb_client
from ..database import PROJECT_ROOT
from .candidates import Candidates

DEFAULT_KEYWORD_CACHE_PATH = PROJECT_ROOT / "data" / "recommendation_keywords.db"


def enrich_candidate_keywords(
    candidates: Candidates,
    connection: sqlite3.Connection,
    token: str | None = None,
    cache_path: str | Path = DEFAULT_KEYWORD_CACHE_PATH,
    max_workers: int = 4,
    refresh: bool = False,
) -> Candidates:
    """Charge uniquement les données manquantes, sans écrire dans la Library.

    refresh=True force le renouvellement des keywords depuis TMDB.
    En cas d'erreur HTTP, les autres réponses réussies restent en cache et
    une exception empêche de classer silencieusement des films incomplets.
    """
    if not 1 <= max_workers <= 8:
        raise ValueError("max_workers doit être compris entre 1 et 8")

    # If we don't have the keywords yet we go looking for them
    pending = {
        movie.id: movie
        for movie in candidates.movies
        if refresh or movie.keyword_ids is None
    }
    if not pending:
        return candidates

    # 1st we look in the sql db
    if not refresh:
        placeholders = ", ".join("?" for _ in pending)
        rows = connection.execute(
            f"""SELECT movies.id, movie_keywords.keyword_id
                FROM movies
                LEFT JOIN movie_keywords ON movie_keywords.movie_id = movies.id
                WHERE movies.id IN ({placeholders})""",
            tuple(pending),
        ).fetchall()
        local_keywords = {}
        for movie_id, keyword_id in rows:
            ids = local_keywords.setdefault(movie_id, set())
            if keyword_id is not None:
                ids.add(keyword_id)
        for movie_id, ids in local_keywords.items():
            pending.pop(movie_id).keyword_ids = ids

    if not pending:
        return candidates

    # 2nd we check the cache
    cache_path = Path(cache_path)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = sqlite3.connect(cache_path)
    try:
        with cache:
            cache.execute("""
                CREATE TABLE IF NOT EXISTS keyword_cache (
                    movie_id INTEGER PRIMARY KEY,
                    keyword_ids TEXT NOT NULL,
                    fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
        if not refresh:
            placeholders = ", ".join("?" for _ in pending)
            rows = cache.execute(
                f"SELECT movie_id, keyword_ids FROM keyword_cache "
                f"WHERE movie_id IN ({placeholders})",
                tuple(pending),
            ).fetchall()
            for movie_id, encoded_ids in rows:
                pending.pop(movie_id).keyword_ids = set(json.loads(encoded_ids))

        if not pending:
            return candidates

        # Last we go fetch in to TMDB. we check the token is still fresh
        if not (tmdb_client.TOKEN if token is None else token):
            raise ValueError(
                "TMDB_READ_TOKEN est nécessaire pour les films non mis en cache"
            )

        errors = {}

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(
                    tmdb_client.get_movie_keyword_ids, movie_id, token=token
                ): movie_id
                for movie_id in pending
            }
            for future in as_completed(futures):
                movie_id = futures[future]
                try:
                    ids = future.result()
                except (
                    requests.RequestException,
                    KeyError,
                    TypeError,
                    ValueError,
                ) as error:
                    errors[movie_id] = error
                    continue
                # update cache with new fetched keywords
                with cache:
                    cache.execute(
                        """INSERT INTO keyword_cache (movie_id, keyword_ids)
                           VALUES (?, ?)
                           ON CONFLICT(movie_id) DO UPDATE SET
                               keyword_ids = excluded.keyword_ids,
                               fetched_at = CURRENT_TIMESTAMP""",
                        (movie_id, json.dumps(sorted(ids))),
                    )
                pending[movie_id].keyword_ids = ids

        if errors:
            raise RuntimeError(
                f"Keywords non chargés pour les films {sorted(errors)} ; "
            ) from next(iter(errors.values()))
    finally:
        cache.close()
    return candidates
