from typing import Optional, Literal
from .models import Movie, LibraryEntry, Event, LibraryItem, MovieStatus
from .tmdb_client import fetch_tmbd_movie, get_movie_poster_path
from .repositories import LibraryRepository, MovieRepository, EventRepository
from sqlite3 import Connection


class LibraryService:
    def __init__(self, connection: Connection) -> None:
        self.connection = connection
        self.movie_repo = MovieRepository(connection=connection)
        self.lib_repo = LibraryRepository(connection=connection)
        self.event_repo = EventRepository(connection=connection)

    def ensure_poster_path(self, movie: Movie) -> str:
        """Fetch and persist a poster once for a movie stored before this field."""
        if movie.poster_path is not None:
            return movie.poster_path
        poster_path = get_movie_poster_path(movie.id)
        with self.connection:
            self.movie_repo.set_poster_path(movie.id, poster_path)
        movie.poster_path = poster_path
        return poster_path

    def add_to_watchlist(self, title: str, year: int | None = None):
        """Adds a new movie to the internal db.
        Movie is fetched from tmdb. New entry logged in personnal library. addition event logged in event db

        Args:
            title (str): Movie title
            year (int | None, optional): Release year . Defaults to None.
        """
        movie = fetch_tmbd_movie(title=title, year=year)
        self.add_to_watchlist_movie(movie)

    def add_to_watchlist_movie(self, movie: Movie) -> None:
        """Add an already resolved TMDB movie to the watchlist."""
        entry = LibraryEntry.from_flags(
            movie_id=movie.id, watched=False, watchlist=True
        )
        event = Event(movie_id=movie.id, event_type="added_to_watchlist")
        with self.connection:
            self.movie_repo.save(movie)
            self.lib_repo.save(entry)
            self.event_repo.add(event=event)

    def mark_watched(self, movie_id: int, rating: Optional[int] = None) -> None:
        event = Event(movie_id=movie_id, event_type="marked_watched", rating=rating)
        with self.connection:
            self.lib_repo.mark_watched(movie_id=movie_id)
            self.event_repo.add(event=event)
            if rating is not None:
                self.lib_repo.update_rating(movie_id=movie_id, rating=rating)

    def like(self, movie_id: int) -> None:
        event = Event(movie_id=movie_id, event_type="liked")
        with self.connection:
            self.lib_repo.like(movie_id)
            self.event_repo.add(event=event)

    def dismiss(self, movie_id: int) -> None:
        event = Event(movie_id=movie_id, event_type="dismissed")
        with self.connection:
            self.lib_repo.dismiss(movie_id=movie_id)
            self.event_repo.add(event=event)

    def remove(self, movie_id: int) -> None:
        event = Event(movie_id=movie_id, event_type="removed")
        with self.connection:
            self.lib_repo.remove(movie_id=movie_id)
            self.event_repo.add(event=event)

    def get_item(self, movie_id: int) -> LibraryItem | None:
        entry = self.lib_repo.get(movie_id=movie_id)
        movie = self.movie_repo.get_movie(movie_id=movie_id)
        if (entry is None) or (movie is None):
            return None
        return LibraryItem(movie=movie, entry=entry)

    def list_items_by_status(self, status: MovieStatus) -> list[LibraryItem]:
        entries = self.lib_repo.list_by_status(status=status)
        movies = self.movie_repo.get_many(
            movie_ids=[entry.movie_id for entry in entries]
        )
        movies_by_id = {movie.id: movie for movie in movies}

        items = [
            LibraryItem(
                movie=movies_by_id[entry.movie_id],
                entry=entry,
            )
            for entry in entries
        ]
        return items

    def add_watched(
        self, title: str, year: Optional[int], rating: Optional[int]
    ) -> None:
        movie = fetch_tmbd_movie(title=title, year=year)
        self.add_watched_movie(movie, rating)

    def add_watched_movie(self, movie: Movie, rating: Optional[int]) -> None:
        """Add an already resolved TMDB movie as watched."""
        entry = LibraryEntry.from_flags(
            movie_id=movie.id, watched=True, watchlist=False, rating=rating
        )
        event = Event(movie_id=movie.id, event_type="marked_watched", rating=rating)
        with self.connection:
            self.movie_repo.save(movie)
            self.lib_repo.save(entry)
            self.event_repo.add(event=event)
