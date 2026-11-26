# Film Bro

Film Bro is a Python student project for maintaining a personal movie library and generating recommendations from TMDB. SQLite stores movie metadata, personal ratings and activity history. The recommendation package combines suggestions from several personally rated films with genre, keyword, watchlist and TMDB rating signals.

The Streamlit interface supports adding, browsing, importing, rating and recommending films.

## System overview

```mermaid
flowchart TD
    N[Notebook or Python caller] --> L[LibraryService]
    L --> T[TMDB client]
    T --> API[TMDB API]
    L --> R[Movie, Library and Event repositories]
    R --> DB[(data/film_bro.db)]
    N --> S[RecommendationService]
    S --> ST[StatisticsRepository]
    ST --> DB
    S --> T
    S --> C[Candidates]
    C --> EN[Keyword enrichment]
    EN --> DB
    EN --> CACHE[(data/recommendation_keywords.db)]
    EN --> T
    S --> E[RecommendationsEngine]
    E --> ST
    E --> DB
    E --> OUT[Ranked Recommendation objects]
```

Library operations write movie metadata, personal entries and events. A recommendation run reads the library, fetches candidate lists, enriches keywords and returns a ranking. Keyword enrichment writes its own cache. Recommendation results live in memory until the caller uses them.

## Environment and setup

The project requires Python 3.14 or newer. `.python-version` selects 3.14 and `uv.lock` records resolved dependencies.

Run commands from the repository root. With `uv` installed, create or synchronize the environment using the following command.

```bash
uv sync --dev
```

Create a local `.env` with your TMDB read token.

```dotenv
TMDB_READ_TOKEN=your_tmdb_read_access_token
```

`tmdb_client.py` loads `.env` from the current working directory when imported and reads the token into the module variable `TOKEN`. The recommendation HTTP helpers also accept an explicit token. Restart the notebook kernel or reload the module after changing an already imported token.

The declared dependencies currently include `requests`, `python-dotenv`, `pandas`, `ipykernel`, `pytest`, `pytest-cov` and `streamlit`. The project also declares `matplotlib`, `surprise`, `torch` and `torchvision` for exploration. The development group includes `pytest` and `pipdeptree`. `requests` handles HTTP, `python-dotenv` loads configuration, and `pandas` and `ipykernel` support exploration. Streamlit runs the library interface in `streamlit_app.py`.

Imports in the current project use the `src.film_bro` package path.

## Library interface

Start the app from the repository root.

```bash
.venv/bin/streamlit run streamlit_app.py
```

Open the localhost URL printed in the terminal. The interface uses `data/film_bro.db` by default and loads the TMDB token from `.env` through the existing client. Set `FILM_BRO_DB_PATH` to use a different SQLite file.

- **Watched and Watchlist** provide separate paginated poster shelves. Search by title and sort by title, date added, release date or rating. The Watched shelf displays personal ratings, and the Watchlist displays community ratings. Select a poster to open the film.
- **Search** requests TMDB matches for a title and optional release year. Results show posters, years and summaries so the user can choose the intended film instead of saving the first match.
- **Import** accepts a Letterboxd data export ZIP through a drag-and-drop uploader. It checks `ratings.csv`, `watched.csv`, and `watchlist.csv`, previews the film counts, then imports on request with progress and a result summary. The ZIP can contain the CSVs in a folder. Existing library edits are preserved, and importing the same export again is safe.
- **Movie page** opens from Library, Search or Recommendations, and can also be linked by TMDB ID. It shows the poster, title, year, overview, community rating and personal rating. Available actions depend on library status: add to watchlist, mark watched with an optional rating, like a saved film, or update a watched film's rating. An existing watched entry cannot be overwritten by Add to watchlist. A saved film loads from SQLite; search and recommendation previews supply the display fields without an extra details request. A direct link to an unsaved film fetches TMDB details. An older saved film with no stored poster path fetches it once and persists the result.
- **Recommendations** uses up to five highest-rated films as seeds when the user clicks Generate recommendations. It shows up to ten ranked films with short summaries and a link to each film page. Results persist across page changes within a session and clear after a library change. A film must be rated before generation is enabled.

The app uses Streamlit pages with a top navigation bar and a hidden movie detail page. Library browsing loads its display fields in one SQLite query, fetches directors for the visible films in a second query, and shows at most twelve posters per page. Search and recommendation results use compact, responsive cards; the movie page keeps its actions beside the poster. The light and dark themes use the brown palette in `.streamlit/config.toml`, with Fraunces headings and DM Sans body text. Each page run opens and closes its own database connection. Film data persists in SQLite across browser sessions and app restarts. TMDB requests happen on submitted searches, Letterboxd imports, recommendation generation, new-film saves, direct links to unsaved films, or one-time poster fetches for older saved films. Poster images load separately from TMDB's image host. Form validation and request failures are displayed in the interface.

## Repository map

| Path | Current responsibility |
| --- | --- |
| `README.md` | Setup, module behavior, recommendation walkthrough and test results. |
| `streamlit_app.py`, `app_pages/` | Streamlit navigation and the Library, Search, Recommendations, Import and Movie pages. |
| `src/film_bro/import_letterboxd.py` | Letterboxd ZIP and local-folder parsing, film matching and safe library merge. |
| `src/film_bro/app_ui.py` | Shared page helpers for database access, movie previews and navigation. |
| `.streamlit/config.toml` | Brown light and dark palettes, spacing, and typography. |
| `pyproject.toml` | Project metadata, Python requirement and dependencies. |
| `uv.lock` | Resolved dependency versions. |
| `.python-version` | Python version selection. |
| `.gitignore` | Excludes virtual environments, Python caches, credentials, database files and backups, local datasets and exports, and notebooks. |
| `.vscode/settings.json` | Enables pytest discovery in `tests/`. |
| `.env` | Local TMDB credentials, ignored by Git. |
| `data/film_bro.db` | Main SQLite database, created by the application and ignored by Git. |
| `data/recommendation_keywords.db` | SQLite keyword cache, created when enrichment needs it and ignored by Git. |
| `Top500.csv` | Local exploration dataset used by the notebook. CSV files are ignored by Git. |
| `src/__init__.py` | Empty package marker. |
| `src/film_bro/__init__.py` | Empty package marker. |
| `src/film_bro/database.py` | Connection settings, database paths, schema initialization and movie-column migration. |
| `src/film_bro/schema.sql` | Main tables, constraints and indexes. |
| `src/film_bro/models.py` | Full movie, personal library and event dataclasses. |
| `src/film_bro/repositories.py` | SQL persistence for movies, library entries and events. |
| `src/film_bro/services.py` | Library operations and their transactions. |
| `src/film_bro/tmdb_client.py` | TMDB search, details, recommendations, keywords and poster-path requests, plus poster image URLs. |
| `src/film_bro/events.py` | Re-exports `Event` and `EventType` from `models.py`. |
| `src/film_bro/insights/models.py` | Statistics result dataclasses and planned preference representations. |
| `src/film_bro/insights/statistics_repository.py` | Global and targeted library statistics. |
| `src/film_bro/recommendation/__init__.py` | Public exports for the recommendation package. |
| `src/film_bro/recommendation/models.py` | `RecoMovie`, `RecommendationWeights` and `Recommendation`. |
| `src/film_bro/recommendation/candidates.py` | Deduplication, seed provenance and feature-to-movie mappings. |
| `src/film_bro/recommendation/enrichment.py` | Keyword reuse, disk caching and concurrent HTTP enrichment. |
| `src/film_bro/recommendation/engine.py` | Feature scoring and final candidate scoring. |
| `src/film_bro/recommendation/service.py` | Seed selection and the complete recommendation workflow. |
| `tests/test_models.py` | Domain validations and TMDB JSON parsing. |
| `tests/test_repositories.py` | SQLite persistence, updates and constraints. |
| `tests/test_statistics_repository.py` | Targeted keyword statistics. |
| `tests/test_recommendation.py` | Candidate handling, cache, concurrency, scoring, and the service workflow. |
| `tests/test_database.py` | Migration of older movie tables without losing rows. |
| `tests/test_streamlit_app.py` | Search selection, movie actions, recommendations, direct links, poster loading, persistence and request errors. |
| `tests/test_tmdb_client.py` | TMDB search, poster-path requests and poster image URLs. |

## Domain models

`models.py` represents both shared movie metadata and personal library state.

| Model | Stored attributes and behavior |
| --- | --- |
| `MovieGenre`, `MovieKeyword` | Immutable TMDB ID and name pairs. |
| `Actor`, `Director` | Immutable TMDB person ID and name pairs. |
| `Movie` | ID, title, overview, release date, genres, keywords, cast, optional director, TMDB vote average, vote count and poster path. |
| `LibraryEntry` | Movie ID, personal status, optional liked/rejected flags and optional personal rating. |
| `LibraryItem` | A `Movie` paired with its `LibraryEntry`. `from_movie()` builds the entry through `from_flags()`. |
| `Event` | Immutable movie ID, event type, optional rating, optional generated event ID and timestamp. |

`Movie.from_json()` parses the detailed TMDB response with appended `credits` and `keywords`. It takes the first crew member whose job is `Director`, or stores `None` when no director is listed. Required missing JSON fields raise `KeyError`. TMDB's `vote_average` field becomes `Movie.vote_avg`. A `poster_path` value is stored as given; an explicit null becomes `""` (no poster), while a missing field remains `None` (not known yet).

`LibraryEntry.from_flags()` applies the following rules.

- A watched film has status `watched`.
- A watchlisted film has status `watchlist`.
- An unwatched, unlisted film with `rejected=True` has status `dismissed`.
- Watched and watchlist flags together raise `ValueError`.
- Watchlist and rejected flags together raise `ValueError`.
- Providing no state raises `ValueError`.
- A film with both `liked=True` and `rejected=True` raises `ValueError`.
- A personal rating requires `watched` status and a value from 1 through 10.

A watched film can carry `rejected=True` as long as it is also unliked. `LibraryEntry.like()` sets the flag to `True` and rejects entries whose `rejected` flag is already `True`. Direct dataclass construction bypasses the checks in `from_flags()`. SQLite enforces its own constraints when data is saved.

`Event` validates ratings in `__post_init__()`. Ratings must be from 1 through 10 and belong to `marked_watched` or `rated` events. A `rated` event requires a rating. The accepted event types are `added_to_watchlist`, `marked_watched`, `rated`, `liked`, `dismissed` and `removed`. SQLite enforces the event type list on insertion.

## Database behavior

`database.connect(path=DEFAULT_DB_PATH)` creates the parent directory, opens SQLite, enables named-column access with `sqlite3.Row` and turns on foreign-key enforcement. The default path is derived from the repository location and points to `data/film_bro.db`.

`initialize_database(connection)` executes `schema.sql`. Its `CREATE ... IF NOT EXISTS` statements create missing tables and indexes. It also adds any missing `vote_avg`, `vote_count` and `poster_path` columns to an older `movies` table, preserving existing rows. Repeated initialization is safe.

The main schema contains nine tables.

| Table | Purpose |
| --- | --- |
| `movies` | TMDB ID, title, overview, release date, nullable `vote_avg` and `vote_count`, `poster_path`, and `fetched_at`. A null poster path is not yet fetched; `""` records a confirmed absence. |
| `genres` | Genre IDs and names. |
| `movie_genres` | Movie-to-genre associations, unique per `(movie_id, genre_id)`. |
| `keywords` | Keyword IDs and names. |
| `movie_keywords` | Movie-to-keyword associations, unique per `(movie_id, keyword_id)`. |
| `people` | Shared actor and director IDs and names. |
| `movie_credits` | Movie/person/role associations, character and billing order. Supported roles include `cast`, `director` and `composer`. The current writer fills cast and director credits, with empty character values. |
| `library_entries` | One personal entry per movie, with status, flags, rating and creation/update timestamps. |
| `library_events` | Multiple timestamped actions per movie, with optional event ratings. |

The association tables let a movie belong to many genres or keywords and let each genre or keyword belong to many movies. Their composite primary keys prevent duplicate pairs.

The primary-key index of `movie_keywords(movie_id, keyword_id)` supports movie-based lookups. `idx_movie_keywords_keyword_movie(keyword_id, movie_id)` supports the reverse lookup by keyword. Genres have the equivalent pair of indexes. Event indexes support lookups by movie and recent activity ordered by timestamp and event ID.

Deleting a movie cascades to its association rows, but a library entry or event referencing that movie restricts deletion. Removing a personal entry through the service preserves its movie metadata and history. Referenced genres and keywords also retain foreign-key protection.

SQLite constrains statuses, Boolean values, rating range, liked/rejected conflicts, dismissed entries and rated events. `CURRENT_TIMESTAMP` supplies stored timestamps. SQLite represents optional Python Boolean values as `NULL`, `0` or `1`.

## Persistence repositories

Repository write methods use the supplied connection. Callers own the transaction, usually through `with connection:`. `LibraryService` wraps its multi-step writes in these transactions.

### MovieRepository

| Method | Current behavior |
| --- | --- |
| `save(movie)` | Upserts the main movie row, replaces genre and keyword associations, and replaces cast/director credits. |
| `get_movie(movie_id)` | Returns a full `Movie`, or `None` for an unknown ID. |
| `get_many(movie_ids)` | Fetches requested movie rows, skips unknown IDs, preserves requested order and repeated IDs, then reconstructs each complete movie. An empty input returns `[]`. |
| `exists(movie_id)` | Returns whether the movie row exists. |
| `set_poster_path(movie_id, poster_path)` | Updates only the poster path after a one-time lookup. |

Saving genres, keywords and people also inserts their reference rows or updates their names. Genre and keyword lists are loaded in name order. Cast order follows the stored billing order. Repeated cast members are collapsed by person ID, keeping their first billing position. A film without a director credit loads with `director=None`.

`get_many()` batches the main movie-row lookup. Reconstruction still performs separate association queries for each returned movie.

`_upsert_movie()` inserts and updates ID, title, overview, release date, TMDB vote average, vote count and poster path. An unknown (`None`) path does not overwrite a known stored path. Resaving refreshes `fetched_at`. Nullable vote columns allow older or incomplete records to load with missing TMDB values.

### LibraryRepository

| Method | Current behavior |
| --- | --- |
| `save(entry)` | Inserts an entry or replaces all personal fields for the existing movie ID. Updates `updated_at` on replacement. |
| `get(movie_id)` | Returns an entry or `None`, converting stored flags back to optional Booleans. |
| `list_all()` | Returns all personal entries with the database's current row order. |
| `list_by_status(status)` | Returns entries matching the supplied status. |
| `mark_watched(movie_id)` | Changes the status to `watched`, preserving the existing flags and rating. |
| `update_rating(movie_id, rating)` | Changes the rating and update timestamp. SQL constraints validate the saved state. |
| `like(movie_id)` | Sets `liked=1` and updates the timestamp. |
| `dismiss(movie_id)` | Sets `dismissed`, sets rejected, clears the rating and sets liked to false. |
| `remove(movie_id)` | Deletes the personal entry. |

These update/delete methods use `WHERE movie_id = ?`. A missing personal entry affects zero rows, and the methods return without raising an error.

### EventRepository

| Method | Current behavior |
| --- | --- |
| `add(event)` | Inserts the movie ID, type and rating. SQLite generates the ID and timestamp. Returns the reloaded stored event. |
| `get(event_id)` | Returns one event or `None`. |
| `recent(limit=20)` | Returns newest events first, ordered by timestamp and then event ID. Negative limits raise `ValueError`. |
| `list_for_movie(movie_id)` | Returns that movie's events in chronological order, using event ID to resolve timestamp ties. |

The history records actions. The current library state is read directly from `library_entries`.

## LibraryService operations

`LibraryService(connection)` creates movie, library and event repositories on the same connection.

| Method | Effect and event |
| --- | --- |
| `add_to_watchlist(title, year=None)` | Searches TMDB, loads the detailed movie, saves its metadata and a watchlist entry, and records `added_to_watchlist`. |
| `add_watched(title, year, rating)` | Searches TMDB, loads and saves the detailed movie, saves a watched entry and records `marked_watched`, optionally with the personal rating. `year` and `rating` are required arguments that can contain `None`. |
| `mark_watched(movie_id, rating=None)` | Changes an existing entry's status, records `marked_watched` and updates the rating when provided. |
| `like(movie_id)` | Sets liked and records `liked`. |
| `dismiss(movie_id)` | Applies the repository's dismissal state and records `dismissed`. |
| `remove(movie_id)` | Removes the personal entry and records `removed`. |
| `get_item(movie_id)` | Returns a full movie/entry pair when both exist, otherwise `None`. |
| `list_items_by_status(status)` | Loads entries of that status, loads the associated movies and returns `LibraryItem` objects. |

Mutating operations commit their database changes together. An exception during the database operations rolls back that transaction. TMDB fetching happens before the transaction used for saving a newly added movie.

Both add methods use `LibraryRepository.save()`. Re-adding an existing movie therefore replaces its personal state. Adding a watched/rated movie to the watchlist clears its previous personal rating and flags. Calling `add_watched()` again replaces the rating and records another watched event.

Update methods can log an action for a movie that exists in `movies` but has no personal entry, because the underlying update affects zero rows while the event can still reference the movie. An entirely unknown movie ID causes the event foreign-key constraint to fail. The `rated` event type is available in the model and schema, with separate rating-event orchestration still awaiting implementation.

A small library-population example follows. Running it calls TMDB and writes the library.

```python
from src.film_bro.database import connect, initialize_database
from src.film_bro.services import LibraryService

connection = connect()
try:
    initialize_database(connection)
    library = LibraryService(connection)
    library.add_watched("Pulp Fiction", year=1994, rating=9)
    library.add_to_watchlist("Fantastic Mr. Fox", year=2009)
    for item in library.list_items_by_status("watched"):
        print(item.movie.title, item.entry.rating)
finally:
    connection.close()
```

## TMDB client

All HTTP functions call `raise_for_status()`, so HTTP failures propagate to their callers. Current function names retain the `tmbd` spelling used in the original code.

| Function | Request and return value |
| --- | --- |
| `search_tmbd_movies(title, year=None)` | Searches `/search/movie` and returns the candidate results for the user to choose from. |
| `fetch_tmbd_id(title, year=None)` | Searches `/search/movie`, optionally using `primary_release_year`. Returns the first result's ID, or `None` when the results list is empty. |
| `movie_from_tmdb_id(tmbd_id)` | Fetches `/movie/{id}` with appended `credits,keywords` and parses a full `Movie`. |
| `fetch_tmbd_movie(title, year=None)` | Combines search and detail fetching. Raises `ValueError` for an empty search result. |
| `get_recommendations_from_movie(movie_id, page=1, language="en-US", token=None, session=None)` | Fetches a page from `/movie/{id}/recommendations` and returns its JSON dictionary, including `results`. Pages below 1 raise `ValueError`. |
| `get_movie_keyword_ids(movie_id, token=None)` | Fetches `/movie/{id}/keywords` and returns a set of keyword IDs. |
| `_read_headers(token=None)` | Uses an explicit token or falls back to the imported `TOKEN`. Raises `ValueError` for an unavailable token. |

Search, detailed movie, recommendation and keyword requests use a 5-second connection timeout and a 20-second read timeout. Recommendations can reuse a supplied session.

Recommendation results include `genre_ids`, while keywords are loaded through enrichment. The current pipeline can score candidates without loading their cast, director or full `Movie` objects.

## Library statistics and insights

`StatisticsRepository(connection)` returns dataclasses from `insights/models.py`.

| Method | Current behavior |
| --- | --- |
| `overview()` | Counts personal entries, statuses, likes, rejections and ratings, and computes the personal average rating. An empty library produces zero counts and a `None` average. |
| `rating_distribution()` | Groups library entries by rating. Unrated entries form a group whose returned `RatingBucket.rating` is `None`, even though its annotation is `int`. |
| `top_rated_movies(limit=20)` | Returns personally rated films in descending rating order. It currently puts the full release-date string in the `year` field, whose annotation is `int`. |
| `genre_statistics()` | Returns aggregate counts and personal average ratings for genres represented in the library, ordered by name. |
| `keyword_statistics()` | Returns the equivalent global keyword statistics. |
| `genre_statistics_by_ids(genre_ids)` | Filters to supplied genre IDs, groups in SQL and returns the same statistics. An empty input returns `[]`. |
| `keyword_statistics_by_ids(kw_ids)` | Filters to supplied keyword IDs in one parameterized SQL query. An empty input returns `[]`. |

`AVG(rating)` and `COUNT(rating)` ignore `NULL` ratings. `library_count` includes all associated personal entries. A keyword represented only by watchlisted films can therefore have a positive library count, zero rated count and a `None` average. A requested feature without any associated library entry produces no row, and the engine supplies its neutral score.

Each `FeatureStatistics` holds feature type, ID, name, library/status counts, liked/rejected counts, rated count and average rating. `LibraryOverview`, `RatingBucket` and `RatedMovieSummary` carry the corresponding global results.

`RecentActivity`, `FeaturePreference` and `PreferenceProfile` define proposed representations for joined activity and preferences. The active engine reads aggregate statistics directly. The preference profile, confidence and affinity representations are awaiting integration. Actor/director types are listed in `FeatureType`, while their aggregate query methods remain to be implemented.

## Recommendation objects

`recommendation/__init__.py` exports `RecoMovie`, `Candidates`, `RecommendationWeights`, `Recommendation`, `enrich_candidate_keywords`, `RecommendationsEngine` and `RecommendationService`.

### RecoMovie

`RecoMovie` stores the lightweight attributes needed by the recommender.

| Field | Meaning |
| --- | --- |
| `id`, `title` | TMDB movie identity. |
| `overview`, `release_date` | Display and descriptive information, defaulting to empty strings when absent from the JSON. |
| `vote_avg`, `vote_count` | TMDB average and count. Missing values default to `None` and zero respectively. |
| `genre_ids` | Set of genre IDs copied from the recommendation result. |
| `keyword_ids` | `None` while loading is pending, an empty set after a successful empty result, or a set of loaded keyword IDs. |
| `poster_path` | TMDB poster path from the recommendation result, or `None` when absent. |

`from_tmdb_reco(data)` parses a single movie result. Required fields include ID, title and `genre_ids`. The enrichment function later updates the same object's `keyword_ids` attribute.

### Recommendation and weights

`Recommendation` carries the selected `RecoMovie`, its numeric final `score` and a `signals` dictionary containing the five component values.

`RecommendationWeights` is immutable. It rejects negative or nonfinite weights and an all-zero configuration. The field `tmdb_frequence` retains its current API spelling. Any nonnegative weights with a positive total can be supplied because the final calculation divides by their total.

## Candidates explained with an example

A seed is a personally rated film used to request recommendations. A candidate is one of the suggested films that might appear in the final ranking.

`Candidates` stores the following three fields.

| Field | Shape | Purpose |
| --- | --- | --- |
| `movies` | `list[RecoMovie]` | One lightweight object for every unique remaining candidate. |
| `sources` | `dict[int, set[int]]` | Candidate movie ID mapped to the seed IDs that suggested it. |
| `seed_ids` | `set[int]` | All seeds used for the current batch. |

Suppose seeds 100 and 200 produce these candidate IDs.

```text
seed 100 -> 10, 20
seed 200 -> 10, 30, 10
```

Assume movie 30 is already watched. The service supplies `{30}` as `excluded_movie_ids`. After `Candidates.from_seeds()` runs, the values have the following shapes.

```python
# movies contains the actual RecoMovie objects for IDs 10 and 20.
movie_ids = [10, 20]
sources = {
    10: {100, 200},
    20: {100},
}
seed_ids = {100, 200}
counts = {10: 2, 20: 1}
```

The duplicate 10 in seed 200's response has no effect on the number of source seeds. Sets keep seed 200 once. Each retained movie also appears once in `movies`.

### How from_seeds builds those values

1. Create empty `movies_by_id` and `sources` dictionaries.
2. Loop over the input dictionary's `(seed_id, response)` pairs.
3. Loop over each response's `results` list.
4. Skip IDs supplied in `excluded_movie_ids`.
5. Parse each retained result into a `RecoMovie`.
6. Call `movies_by_id.setdefault(movie.id, movie)`. This inserts the first object for that ID and preserves it on later occurrences.
7. Call `sources.setdefault(movie.id, set()).add(seed_id)`. This creates the seed set when needed and adds the current seed.
8. Return a `Candidates` object containing the dictionary's movie objects, the provenance dictionary and the input's seed IDs.

Movie order follows the first occurrence in the input responses. `seed_ids` includes seeds with empty responses or responses entirely removed by filtering. Those seeds still count in the denominator of the frequency signal.

`from_tmdb(data, seed_id)` is a convenience wrapper for a single response. It calls `from_seeds({seed_id: data})`. Both constructors parse data already fetched by a caller.

### Counts and feature mappings are computed properties

`counts` derives the number of seeds from `sources` whenever accessed.

`genres` builds a reverse mapping from genre ID to candidate movie IDs. `keywords` builds the equivalent keyword mapping from the currently loaded `keyword_ids`.

For example, suppose the objects contain the following attributes after enrichment.

```text
movie 10 -> genres {18, 53}, keywords {3, 9}
movie 20 -> genres {18},     keywords {3}
```

The properties produce the following dictionaries and sets.

```python
genres = {18: {10, 20}, 53: {10}}
keywords = {3: {10, 20}, 9: {10}}
genre_ids = {18, 53}
keyword_ids = {3, 9}
```

`keyword_ids` returns `set(self.keywords)`. Iterating a dictionary produces its keys, so this gives the unique keyword IDs. `genre_ids` works the same way. Each property creates a fresh mapping or set when read, so later enrichment is reflected automatically.

These reverse mappings are Python objects in memory. The SQL association tables remain in the database. The engine uses the unique IDs to request each feature's library statistics once for the batch, then reuses the returned scores for every candidate containing that feature.

## Keyword enrichment and caching

`enrich_candidate_keywords()` receives candidates, the main database connection and optional token, cache path, worker count and refresh flag. It returns the same `Candidates` object after updating its movie objects in place.

The normal resolution order is memory, main library database, keyword cache and TMDB.

1. Build `pending`, a dictionary from movie ID to movie object for candidates whose keywords are `None`.
2. Query `movies` and `movie_keywords` in the main database once for those IDs. A stored movie with zero keyword associations receives an empty set.
3. Set those movies' keyword attributes and remove their IDs from `pending`.
4. Open the separate keyword cache when unresolved movies remain. Fetch all their existing cache rows with one query.
5. Decode cached JSON lists to sets, assign them and remove their IDs from `pending`.
6. Submit one HTTP keyword request per remaining movie ID.
7. As each request finishes, write its result to the cache and attach it to the corresponding movie.

An expression such as `pending.pop(movie_id).keyword_ids = ids` removes that ID from the work still to do and updates the referenced movie object. The object remains in `candidates.movies`.

The cache contains one `keyword_cache` table with `movie_id`, a JSON list in `keyword_ids`, and `fetched_at`. A successful empty response is stored as `[]`, preventing repeated empty-result requests. Cache timestamps record fetching, with refresh controlled explicitly by the caller.

`max_workers=4` allows four simultaneous HTTP calls. The accepted range is 1 through 8. `ThreadPoolExecutor` starts the calls, a `Future` represents each pending HTTP result, and the `futures` dictionary associates each future with the correct movie ID. `as_completed()` lets the function process responses in completion order. SQLite work runs in the calling thread.

On a handled HTTP or response-parsing failure, successful responses remain cached. After processing the batch the function raises `RuntimeError` listing the failed IDs. Retrying reuses those successful values. Each HTTP request is attempted once per enrichment call.

`refresh=True` forces all candidates through TMDB, including ones with loaded, local or cached keywords. It updates the cache and the in-memory candidates. The library's own keyword associations remain the source used first on later ordinary runs for stored movies.

A fresh `Candidates` object is built for each service run. Recommendation-list HTTP calls run again. The persistent keyword cache is reused across these objects and process restarts.

## Recommendation service workflow

`RecommendationService(connection, weights=..., token=None, cache_path=..., max_workers=4)` creates statistics and library repositories and a `RecommendationsEngine`. The default cache is `data/recommendation_keywords.db`.

`collect_candidates(seed_limit=5, language="en-US")` performs the following work.

1. Load the top personally rated films, ordered by descending personal rating.
2. Raise `ValueError` when the library has no rated films.
3. Collect the IDs whose library status is `watched` or `dismissed` for exclusion. Watchlisted films remain eligible.
4. Fetch page 1 of TMDB recommendations for every seed, sequentially through one HTTP session.
5. Build `Candidates.from_seeds()` from the responses and excluded IDs.

The seed count is a maximum. A library with fewer rated films uses those available films. There is currently no minimum seed rating threshold or explicit tie-breaker for equal seed ratings.

`recommend(limit=10, seed_limit=5, language="en-US", refresh_keywords=False)` collects candidates, enriches keywords when their weight is positive, asks the engine for score details, sorts the results and returns up to `limit` `Recommendation` objects. Negative limits and seed limits below 1 raise `ValueError`. A zero result limit returns an empty list before collection.

The result limit is applied after scoring all eligible candidates from the fetched pages. Keyword enrichment therefore covers all remaining candidates when its weight is positive. Setting `keywords_weight=0` skips enrichment. The current service uses one recommendation page per seed, while the lower-level TMDB helper exposes a page argument.

## Scoring behavior

`RecommendationsEngine(stat_repo, library_repo, weights)` computes two levels of score.

- `keywords_scores(candidates)` produces `{keyword_id: score}` using at most one targeted statistics query.
- `genres_scores(candidates)` produces `{genre_id: score}` in the same way.
- `score_details(candidates)` reuses those feature scores while computing each candidate's five signals and final score. It reads the current personal entries and excludes watched/dismissed IDs again.
- `candidates_scores(candidates)` returns `{movie_id: score}` in descending score order. Equal scores use ascending movie ID.

Feature scores use `personal_average_rating / 10`. Unknown features or features with zero personal ratings receive 0.5. If a film has several keywords, its keyword signal is the arithmetic mean of those keyword scores. Its genre signal is calculated similarly. A film with an empty feature set receives 0.5 for that component.

A library film associated with several queried keywords contributes to each of those keyword averages. The final movie signal averages these per-feature means, giving each feature equal weight. `rated_count` is returned by the statistics repository, while the current scoring formula uses only the mean.

| Signal key | Current calculation | Default weight |
| --- | --- | --- |
| `keywords` | Mean personal keyword score for this movie. | 0.30 |
| `genres` | Mean personal genre score for this movie. | 0.25 |
| `rating` | TMDB average divided by 10 when vote count is positive and an average exists, otherwise 0.5. | 0.10 |
| `tmdb_frequency` | Number of distinct source seeds divided by total seeds in the batch. | 0.25 |
| `watchlist` | 1.0 for a film in the personal watchlist, otherwise 0.0. | 0.10 |

For the default weights, the score is calculated as follows.

```text
score = 0.30 * keywords
      + 0.25 * genres
      + 0.10 * rating
      + 0.25 * tmdb_frequency
      + 0.10 * watchlist
```

For custom weights the engine divides that weighted sum by the total weight. A movie suggested by two of three seeds gets a frequency signal of `2 / 3`. A keyword with personal notes 9 and 7 gets feature score `(9 + 7) / 2 / 10 = 0.8`.

The neutral score of 0.5 and the five default weights are initial heuristics chosen for this prototype. The current formula treats a positive vote count as sufficient to use the TMDB average. It gives equal frequency credit to each seed and leaves the seed's exact personal rating out of that frequency calculation. Like flags, actors, directors and keyword rarity are available in parts of the data model, with scoring based on the five signals above.

Empty candidates return an empty score mapping. Nonempty candidates require seed IDs. When the keyword weight is positive, any candidate still carrying `keyword_ids=None` causes a `ValueError`, so enrichment must finish before that scoring call.

The service returns the same five signals in `Recommendation.signals`, with the final score stored separately as `Recommendation.score`. Scores express ranking preference on the configured scale.

## Running recommendations

Run from the repository root after configuring the token and adding personally rated films.

```python
from src.film_bro.database import connect, initialize_database
from src.film_bro.recommendation import RecommendationService, RecommendationWeights

connection = connect()
try:
    initialize_database(connection)
    service = RecommendationService(
        connection,
        weights=RecommendationWeights(),
        max_workers=4,
    )
    results = service.recommend(limit=10, seed_limit=5)
    for result in results:
        print(result.movie.title, round(result.score, 3), result.signals)
finally:
    connection.close()
```

To inspect intermediate candidates manually, call `service.collect_candidates()`, read `candidates.counts`, and pass those candidates to `enrich_candidate_keywords()` before calling `service.engine.score_details(candidates)`.

## Local notebooks

Git ignores `notebooks/` and local datasets. The Python example above shows how to run the recommendation service from a clean checkout. The local `notebooks/explore.ipynb` uses a machine-specific repository path.

The notebook includes TMDB detail fetching, poster-path and image-URL inspection, SQLite initialization, repeated watchlist additions, CSV exploration, grouped statistics, sample population of ten watched films with random ratings from 8 through 10, and recommendation generation through the imported `RecommendationService`. Re-running population cells writes new events and replaces personal states or ratings through the add methods.

The CSV import loop skips the first row because it checks `if index`, catches and skips exceptions, and sleeps after selected iterations. The `zip` object explored earlier is consumed by conversion to a list.

An older local `PreferenceEngine` sketch remains in an exploration cell. `genre_preference()` references an undefined `stats` variable and has no returned result. Its affinity helper combines a raw average rating, a liked/rejected fraction and a watched fraction. The active recommendation package uses `RecommendationsEngine` and the scoring behavior documented above.

Running the entire notebook executes its API requests and library writes as well as its display cells. The recommendation implementation itself now lives in the Python modules imported near the end.

## Test results

Run the complete suite with the following command.

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider
```

The complete suite passes with **69 tests**. Movie round trips include TMDB vote fields, poster paths and missing director credits, and initialization migrates older movie tables.

The Streamlit cases use temporary databases and simulated TMDB responses. They exercise choosing the correct search result, saving watched and watchlisted films, liking, rating changes, recommendation navigation, direct movie links, poster loading, persistence across sessions, empty-title validation, a failed TMDB request, and the Letterboxd upload flow. Import tests also cover nested ZIP exports, malformed uploads, progress, repeat imports and initialization of a new database.

The focused recommendation and statistics tests pass with the following command.

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_recommendation.py tests/test_statistics_repository.py
```

Those nine tests exercise candidate deduplication and provenance, grouped statistics, memory/library/disk reuse, caching empty keyword responses, bounded HTTP concurrency, partial enrichment failure and retry, score components, watched-film exclusion, empty inputs, keyword-disabled scoring, missing seed ratings and the service workflow.

`test_models.py` exercises entry validation, library-item creation and detailed movie JSON parsing. `test_repositories.py` also exercises existence checks, cast deduplication, personal entry updates and deletion, filtering and SQLite constraints. The full-movie comparisons also verify persistence of TMDB vote fields and poster paths. `test_database.py` checks the older-table migration, and `test_tmdb_client.py` checks poster-path requests and URL construction.

Recommendation HTTP responses are simulated. Fixtures create temporary or in-memory SQLite databases. Live TMDB authentication and network timing remain outside these tests. `LibraryService` and the event repository have no dedicated test suite yet. The current statistics test focuses on targeted keyword aggregation, with broader statistics behavior documented from the implementation.
