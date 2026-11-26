"""A single detail and action page for library, search, and recommendations."""

import sqlite3

import requests
import streamlit as st

from src.film_bro.app_ui import community_rating, open_library, preview_from_movie
from src.film_bro.tmdb_client import movie_from_tmdb_id, poster_url

raw_movie_id = st.query_params.get("id")
try:
    movie_id = int(raw_movie_id)
    if movie_id <= 0:
        raise ValueError
except (TypeError, ValueError):
    st.error("Choose a film from your library, search results, or recommendations.")
    st.page_link("app_pages/search.py", label="Search films", icon=":material/search:")
    st.stop()

return_pages = {
    "app_pages/library.py": "Back to watched",
    "app_pages/watchlist.py": "Back to watchlist",
    "app_pages/search.py": "Back to search",
    "app_pages/recommendations.py": "Back to recommendations",
}
return_page = {
    "watched": "app_pages/library.py",
    "watchlist": "app_pages/watchlist.py",
}.get(st.query_params.get("from"), st.session_state.get("movie_return_page"))
if return_page not in return_pages:
    return_page = "app_pages/library.py"
st.page_link(return_page, label=return_pages[return_page], icon=":material/arrow_back:")

with open_library() as library:
    entry = library.lib_repo.get(movie_id)
    stored_movie = library.movie_repo.get_movie(movie_id) if entry else None
    full_movie = stored_movie

    if stored_movie is not None and stored_movie.poster_path is None:
        try:
            with st.spinner("Loading the poster…"):
                library.ensure_poster_path(stored_movie)
        except (requests.RequestException, ValueError, KeyError, sqlite3.Error):
            st.warning("The poster could not be loaded. Try again later.")

    if stored_movie is not None:
        preview = preview_from_movie(stored_movie)
    else:
        preview = st.session_state.get("movie_preview")
        cached_movie = st.session_state.get("movie_full")
        if cached_movie is not None and cached_movie.id == movie_id:
            full_movie = cached_movie
        else:
            try:
                with st.spinner("Loading film details…"):
                    full_movie = movie_from_tmdb_id(movie_id)
            except requests.RequestException:
                if preview is None or preview["id"] != movie_id:
                    st.error("TMDB could not be reached. Try opening this film again later.")
                    st.stop()
            except (ValueError, KeyError, StopIteration):
                if preview is None or preview["id"] != movie_id:
                    st.error("TMDB returned incomplete details for this film.")
                    st.stop()
            else:
                st.session_state.movie_full = full_movie
        if preview is None or preview["id"] != movie_id:
            preview = preview_from_movie(full_movie)

    if st.session_state.notice:
        st.success(st.session_state.notice)
        st.session_state.notice = None

    poster_col, detail_col = st.columns([1, 2.5], gap="medium")
    with poster_col:
        image_url = poster_url(preview["poster_path"])
        if image_url:
            st.image(image_url, width="stretch", alt=f"Poster for {preview['title']}")
        else:
            st.info("No poster available")

    with detail_col:
        st.title(preview["title"])
        director = full_movie.director if full_movie is not None else None
        st.caption(f"Directed by {director.name}" if director else "Director unavailable")
        year = (preview["release_date"] or "")[:4]
        status = entry.status if entry else None
        status_label = {
            "watched": "Watched",
            "watchlist": "In watchlist",
            "dismissed": "Dismissed",
            None: "Not in your library",
        }[status]
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.caption(year or "Release year unknown", width="content")
            st.badge(status_label, color="primary")

        community_col, personal_col = st.columns(2)
        community_col.metric("Community rating", community_rating(preview), border=True)
        personal_col.metric(
            "Your rating",
            f"{entry.rating}/10" if entry and entry.rating else "Not rated",
            border=True,
        )

        st.markdown("**Overview**")
        st.write(preview["overview"] or "No overview available yet.")

    detail_col.subheader("Your library")
    if entry is None or entry.status == "watchlist":
        rating = detail_col.number_input(
            "Your rating (optional when marking watched)",
            min_value=1,
            max_value=10,
            value=None,
            step=1,
            placeholder="1–10",
            width=220,
            key=f"movie_rating_{movie_id}",
        )
    else:
        rating = None

    with detail_col.container(horizontal=True):
        mark_watched = st.button(
            "Watched" if status == "watched" else "Mark watched",
            type="primary" if status in {None, "watchlist"} else "secondary",
            icon=":material/check:",
            disabled=status in {"watched", "dismissed"},
            key="movie_mark_watched",
        )
        add_to_watchlist = st.button(
            "In watchlist" if status == "watchlist" else "Add to watchlist",
            icon=":material/bookmark_add:",
            disabled=entry is not None,
            key="movie_add_to_watchlist",
        )
        liked = entry is not None and entry.liked is True
        like = st.button(
            "Liked" if liked else "Like",
            icon=":material/favorite:",
            disabled=entry is None or liked or entry.rejected is True,
            key="movie_like",
        )

    if entry is None:
        detail_col.caption("Add the film to your library before liking it.")
    elif status == "dismissed":
        detail_col.caption("Dismissed films cannot be changed here yet.")

    try:
        if mark_watched:
            personal_rating = int(rating) if rating is not None else None
            if entry is None:
                if full_movie is None:
                    with st.spinner("Loading the film from TMDB…"):
                        full_movie = movie_from_tmdb_id(movie_id)
                library.add_watched_movie(full_movie, personal_rating)
            else:
                library.mark_watched(movie_id, personal_rating)
            st.session_state.recommendations = None
            st.session_state.notice = f"Saved “{preview['title']}” as watched."
            st.rerun()

        if add_to_watchlist:
            if full_movie is None:
                with st.spinner("Loading the film from TMDB…"):
                    full_movie = movie_from_tmdb_id(movie_id)
            library.add_to_watchlist_movie(full_movie)
            st.session_state.recommendations = None
            st.session_state.notice = f"Added “{preview['title']}” to your watchlist."
            st.rerun()

        if like:
            library.like(movie_id)
            st.session_state.recommendations = None
            st.session_state.notice = f"Liked “{preview['title']}”."
            st.rerun()
    except requests.RequestException:
        st.error("TMDB could not be reached. Try again later.")
    except (ValueError, KeyError, StopIteration, sqlite3.Error) as error:
        st.error(f"The film could not be updated. {error}")

    if status == "watched":
        with detail_col.form(f"update_rating_{movie_id}", border=False):
            with st.container(horizontal=True, vertical_alignment="bottom", gap="small"):
                updated_rating = st.number_input(
                    "Your rating",
                    min_value=1,
                    max_value=10,
                    value=entry.rating,
                    step=1,
                    placeholder="1–10",
                    width=220,
                    key=f"update_rating_value_{movie_id}",
                )
                save_rating = st.form_submit_button(
                    "Save rating", icon=":material/star:", key="save_rating"
                )
        if save_rating:
            if updated_rating is None:
                detail_col.error("Choose a rating from 1 to 10.")
            elif updated_rating == entry.rating:
                detail_col.info("That rating is already saved.")
            else:
                try:
                    library.mark_watched(movie_id, int(updated_rating))
                except (ValueError, sqlite3.Error) as error:
                    detail_col.error(f"The rating could not be saved. {error}")
                else:
                    st.session_state.recommendations = None
                    st.session_state.notice = f"Updated your rating for “{preview['title']}”."
                    st.rerun()
