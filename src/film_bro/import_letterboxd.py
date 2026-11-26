"""Read a Letterboxd export and merge its films into the local library."""

import glob
import warnings
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path, PurePosixPath
from sqlite3 import Connection
from typing import BinaryIO, Callable
from zipfile import BadZipFile, ZipFile

import pandas as pd

from src.film_bro.database import connect, initialize_database
from src.film_bro.services import LibraryService
from src.film_bro.tmdb_client import fetch_tmbd_id, movie_from_tmdb_id

ROOT = Path(__file__).resolve().parents[2]
REQUIRED_COLUMNS = {
    "ratings": ["Letterboxd URI", "Rating"],
    "watched": ["Name", "Year", "Letterboxd URI"],
    "watchlist": ["Name", "Year", "Letterboxd URI"],
}
MAX_CSV_BYTES = 50 * 1024 * 1024


@dataclass(frozen=True)
class LetterboxdData:
    watched: pd.DataFrame
    watchlist: pd.DataFrame

    @property
    def rated_count(self) -> int:
        return int(self.watched["rating"].notna().sum())


@dataclass(frozen=True)
class ImportResult:
    watched_added: int
    watchlist_added: int
    promoted: int
    already_present: int
    unmatched: tuple[str, ...]


def _get_latest_letterboxd() -> str:
    """Find the latest locally extracted Letterboxd folder."""
    folders = glob.glob("letterboxd-*", root_dir=ROOT)
    if not folders:
        raise FileNotFoundError("No Letterboxd folder found")
    dated_folders = {"".join(path.split("-")[2:7]): path for path in folders}
    return dated_folders[max(dated_folders)]


def _read_csv(source: BinaryIO | Path, name: str) -> pd.DataFrame:
    try:
        frame = pd.read_csv(source, encoding="utf-8-sig")
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeError) as exc:
        raise ValueError(f"{name}.csv could not be read as a Letterboxd CSV file.") from exc

    missing = set(REQUIRED_COLUMNS[name]) - set(frame.columns)
    if missing:
        raise ValueError(f"{name}.csv is missing: {', '.join(sorted(missing))}.")
    frame = frame[REQUIRED_COLUMNS[name]].copy()

    if frame["Letterboxd URI"].isna().any() or frame[
        "Letterboxd URI"
    ].astype(str).str.strip().eq("").any():
        raise ValueError(f"{name}.csv has a film without a Letterboxd URI.")
    if frame["Letterboxd URI"].duplicated().any():
        raise ValueError(f"{name}.csv contains duplicate film links.")

    if name in ("watched", "watchlist"):
        if frame["Name"].isna().any() or frame["Name"].astype(str).str.strip().eq("").any():
            raise ValueError(f"{name}.csv has a film without a name.")
        years = pd.to_numeric(frame["Year"], errors="coerce")
        invalid_years = frame["Year"].notna() & (
            years.isna() | (years.notna() & (years % 1 != 0))
        )
        if invalid_years.any():
            raise ValueError(f"{name}.csv contains an invalid year.")
        frame["Year"] = years
    else:
        stars = pd.to_numeric(frame["Rating"], errors="coerce")
        invalid_ratings = frame["Rating"].notna() & stars.isna()
        invalid_ratings |= stars.notna() & (
            (stars < 0.5) | (stars > 5) | (stars * 2 % 1 != 0)
        )
        if invalid_ratings.any():
            raise ValueError("ratings.csv contains an invalid star rating.")
        frame["Rating"] = stars
    return frame


def _build_data(tables: dict[str, pd.DataFrame]) -> LetterboxdData:
    watched = tables["watched"]
    watchlist = tables["watchlist"].loc[
        ~tables["watchlist"]["Letterboxd URI"].isin(watched["Letterboxd URI"])
    ]
    watched = watched.merge(
        tables["ratings"], on="Letterboxd URI", how="left", validate="one_to_one"
    )
    watched["rating"] = pd.Series(
        [None if pd.isna(stars) else int(stars * 2) for stars in watched["Rating"]],
        index=watched.index,
        dtype=object,
    )
    return LetterboxdData(
        watched=watched.drop(columns="Rating"),
        watchlist=watchlist,
    )


def load_letterboxd_zip(source: BinaryIO) -> LetterboxdData:
    """Read the three CSVs from an uploaded export without extracting files."""
    try:
        with ZipFile(source) as archive:
            tables = {}
            for name in REQUIRED_COLUMNS:
                filename = f"{name}.csv"
                matches = [
                    info
                    for info in archive.infolist()
                    if not info.is_dir()
                    and PurePosixPath(info.filename).name == filename
                    and "__MACOSX" not in PurePosixPath(info.filename).parts
                ]
                if not matches:
                    raise ValueError(f"The ZIP export is missing {filename}.")
                if len(matches) > 1:
                    raise ValueError(f"The ZIP export contains more than one {filename}.")
                if matches[0].file_size > MAX_CSV_BYTES:
                    raise ValueError(f"{filename} is too large to import (50 MB limit).")
                with archive.open(matches[0]) as member:
                    # Limit the bytes actually read as well as the size in the ZIP header.
                    csv_bytes = member.read(MAX_CSV_BYTES + 1)
                if len(csv_bytes) > MAX_CSV_BYTES:
                    raise ValueError(f"{filename} is too large to import (50 MB limit).")
                tables[name] = _read_csv(BytesIO(csv_bytes), name)
    except BadZipFile as exc:
        raise ValueError("Upload a valid Letterboxd ZIP export.") from exc
    return _build_data(tables)


def _load_local_data() -> LetterboxdData:
    folder = ROOT / _get_latest_letterboxd()
    tables = {}
    for name in REQUIRED_COLUMNS:
        path = folder / f"{name}.csv"
        if not path.is_file():
            raise FileNotFoundError(f"Couldn't find {name}.csv in {folder.name} folder")
        tables[name] = _read_csv(path, name)
    return _build_data(tables)


def import_letterboxd_data(
    connection: Connection | None = None,
    *,
    data: LetterboxdData | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> ImportResult:
    """Add missing films and promote watchlisted films without replacing edits."""
    if data is None:
        data = _load_local_data()

    owns_connection = connection is None
    db = connect() if connection is None else connection
    library = LibraryService(connection=db)
    watched_added = watchlist_added = promoted = already_present = processed = 0
    unmatched: list[str] = []
    total = len(data.watched) + len(data.watchlist)

    def report_progress() -> None:
        nonlocal processed
        processed += 1
        if on_progress is not None:
            on_progress(processed, total)

    try:
        if owns_connection:
            initialize_database(db)
        for title, year, rating in data.watched[
            ["Name", "Year", "rating"]
        ].itertuples(index=False, name=None):
            year = None if pd.isna(year) else int(year)
            movie_id = fetch_tmbd_id(title, year)
            if movie_id is None:
                unmatched.append(f"{title} ({year or 'year unknown'})")
                warnings.warn(f"Couldn't find {title} ({year}) in TMDB", stacklevel=2)
            else:
                existing = library.lib_repo.get(movie_id)
                if existing is None:
                    library.add_watched_movie(movie_from_tmdb_id(movie_id), rating)
                    watched_added += 1
                elif existing.status == "watchlist":
                    library.mark_watched(movie_id, rating)
                    promoted += 1
                else:
                    already_present += 1
            report_progress()

        for title, year in data.watchlist[["Name", "Year"]].itertuples(
            index=False, name=None
        ):
            year = None if pd.isna(year) else int(year)
            movie_id = fetch_tmbd_id(title, year)
            if movie_id is None:
                unmatched.append(f"{title} ({year or 'year unknown'})")
                warnings.warn(f"Couldn't find {title} ({year}) in TMDB", stacklevel=2)
            elif library.lib_repo.get(movie_id) is None:
                library.add_to_watchlist_movie(movie_from_tmdb_id(movie_id))
                watchlist_added += 1
            else:
                already_present += 1
            report_progress()
    finally:
        if owns_connection:
            db.close()

    return ImportResult(
        watched_added=watched_added,
        watchlist_added=watchlist_added,
        promoted=promoted,
        already_present=already_present,
        unmatched=tuple(unmatched),
    )
