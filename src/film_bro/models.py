from dataclasses import dataclass
from typing import Optional, Literal

MovieStatus = Literal["watchlist", "watched", "dismissed"]
EventType = Literal[
    "added_to_watchlist",
    "marked_watched",
    "rated",
    "liked",
    "dismissed",
    "removed",
]


@dataclass(frozen=True)
class MovieGenre:
    id: int
    name: str


@dataclass(frozen=True)
class Actor:
    id: int
    name: str


@dataclass(frozen=True)
class Director:
    id: int
    name: str


@dataclass(frozen=True)
class MovieKeyword:
    id: int
    name: str


@dataclass
class Movie:
    id: int
    title: str
    overview: str
    release_date: str
    genres: list[MovieGenre]
    keywords: list[MovieKeyword]
    cast: list[Actor]
    director: Director | None
    vote_avg: float | None = None
    vote_count: int | None = None
    # None means not fetched yet; "" means TMDB confirmed there is no poster.
    poster_path: str | None = None

    @classmethod
    def from_json(cls, data: dict):
        director_data = next(
            (
                crew_member
                for crew_member in data["credits"]["crew"]
                if crew_member.get("job") == "Director"
            ),
            None,
        )
        poster_path = data.get("poster_path")
        if "poster_path" in data and poster_path is None:
            poster_path = ""

        return cls(
            id=data["id"],
            title=data["title"],
            overview=data["overview"],
            release_date=data["release_date"],
            vote_avg=data.get("vote_average"),
            vote_count=data.get("vote_count"),
            poster_path=poster_path,
            genres=[
                MovieGenre(id=genre["id"], name=genre["name"])
                for genre in data["genres"]
            ],
            keywords=[
                MovieKeyword(id=keyword["id"], name=keyword["name"])
                for keyword in data["keywords"]["keywords"]
            ],
            cast=[
                Actor(id=actor["id"], name=actor["name"])
                for actor in data["credits"]["cast"]
            ],
            director=(
                Director(id=director_data["id"], name=director_data["name"])
                if director_data is not None
                else None
            ),
        )


@dataclass
class LibraryEntry:
    movie_id: int
    status: MovieStatus
    liked: Optional[bool]
    rejected: Optional[bool]
    rating: Optional[int]

    @classmethod
    def from_flags(
        cls,
        movie_id: int,
        watched: bool,
        watchlist: bool,
        liked: Optional[bool] = None,
        rejected: Optional[bool] = None,
        rating: Optional[int] = None,
    ) -> "LibraryEntry":
        match watched, watchlist, rejected is True:
            case True, True, _:
                raise ValueError("A movie cannot be watched and on the watchlist")
            case False, True, True:
                raise ValueError("A movie cannot be on the watchlist and dismissed")
            case True, False, _:
                status: MovieStatus = "watched"
            case False, True, False:
                status: MovieStatus = "watchlist"
            case False, False, True:
                status: MovieStatus = "dismissed"
            case False, False, False:
                raise ValueError("Choose one state: watched, watchlist, or dismissed")

        if liked is True and rejected is True:
            raise ValueError("A movie cannot be both liked and rejected")

        if rating is not None:
            if status != "watched":
                raise ValueError("Only watched movies can be rated")
            if not 1 <= rating <= 10:
                raise ValueError("Rating must be between 1 and 10")

        return cls(
            movie_id=movie_id,
            status=status,
            liked=liked,
            rejected=rejected,
            rating=rating,
        )

    def like(self):
        if self.rejected is True:
            raise ValueError("A rejected movie cannot also be liked")
        self.liked = True


@dataclass(frozen=True)
class LibraryBrowseItem:
    """The movie and library fields needed to browse saved films."""

    id: int
    title: str
    overview: str
    release_date: str | None
    vote_avg: float | None
    vote_count: int | None
    poster_path: str | None
    status: MovieStatus
    liked: bool
    rating: int | None
    created_at: str


@dataclass
class LibraryItem:
    movie: Movie
    entry: LibraryEntry

    @classmethod
    def from_movie(
        cls,
        movie: Movie,
        watched: bool,
        watchlist: bool,
        liked: Optional[bool],
        rejected: Optional[bool],
        rating: Optional[int],
    ) -> "LibraryItem":
        entry = LibraryEntry.from_flags(
            movie_id=movie.id,
            watched=watched,
            watchlist=watchlist,
            liked=liked,
            rejected=rejected,
            rating=rating,
        )

        return cls(
            entry=entry,
            movie=movie,
        )


@dataclass(frozen=True)
class Event:
    movie_id: int
    event_type: EventType
    rating: Optional[int] = None
    id: Optional[int] = None
    occurred_at: Optional[str] = None

    def __post_init__(self) -> None:
        if self.rating is not None:
            if not 1 <= self.rating <= 10:
                raise ValueError("Event rating must be between 1 and 10")
            if self.event_type not in ("marked_watched", "rated"):
                raise ValueError(
                    "Only marked_watched and rated events can contain a rating"
                )

        if self.event_type == "rated" and self.rating is None:
            raise ValueError("A rated event must contain a rating")
