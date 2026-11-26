"""Search TMDB and choose an exact film before saving it."""

from datetime import date

import requests
import streamlit as st

from src.film_bro.app_ui import (
    community_rating,
    open_library,
    open_movie,
    preview_from_search_result,
)
from src.film_bro.tmdb_client import poster_url, search_tmbd_movies

st.title("Find a film")
st.caption("Search by title, compare the matches, then open the film you mean.")

with st.form("movie_search", width=900):
    query_col, year_col = st.columns([4, 1], vertical_alignment="bottom")
    with query_col:
        query = st.text_input(
            "Title",
            placeholder="Pulp Fiction",
            key="search_query",
            persist_state="session",
        )
    with year_col:
        year = st.number_input(
            "Release year (optional)",
            min_value=1870,
            max_value=date.today().year + 5,
            value=None,
            step=1,
            key="search_year",
            persist_state="session",
        )
    submitted = st.form_submit_button(
        "Search films", type="primary", icon=":material/search:", key="search_submit"
    )

if submitted:
    st.session_state.search_results = None
    if not query.strip():
        st.error("Enter a film title to search.")
    else:
        try:
            with st.spinner("Searching TMDB…"):
                matches = search_tmbd_movies(query, int(year) if year is not None else None)
        except requests.RequestException:
            st.error("TMDB could not be reached. Check your connection and try again.")
        except (ValueError, KeyError) as error:
            st.error(f"The search could not be completed. {error}")
        else:
            st.session_state.search_results = [
                preview_from_search_result(match) for match in matches
            ]
            st.session_state.search_terms = query.strip()

results = st.session_state.search_results
if results is not None:
    if not results:
        st.info("No matching films found. Try another title or remove the year.")
    else:
        st.subheader(f"Results for “{st.session_state.search_terms}”")
        st.caption(f"{len(results)} {'film' if len(results) == 1 else 'films'}")
        with open_library() as library:
            statuses = {entry.movie_id: entry.status for entry in library.lib_repo.list_all()}

        with st.grid("auto", min_column_width=340, gap="small"):
            for position, movie in enumerate(results):
                year_label = (movie["release_date"] or "")[:4]
                with st.container(
                    border=True,
                    height="stretch",
                    gap="small",
                    key=f"film_card_search_{movie['id']}_{position}",
                ):
                    poster_col, details_col = st.columns([1, 2.5], gap="small")
                    with poster_col:
                        image_url = poster_url(movie["poster_path"])
                        if image_url:
                            st.image(
                                image_url,
                                width="stretch",
                                alt=f"Poster for {movie['title']}",
                            )
                        else:
                            st.caption("No poster")
                    with details_col:
                        title = movie["title"] + (f" ({year_label})" if year_label else "")
                        st.subheader(title)
                        status = statuses.get(movie["id"])
                        status_text = {
                            "watched": " · Watched",
                            "watchlist": " · In your watchlist",
                            "dismissed": " · Dismissed",
                        }.get(status, "")
                        st.caption(
                            f"Community: {community_rating(movie)}{status_text}"
                        )
                        if movie["overview"]:
                            overview = movie["overview"]
                            st.write(overview[:85] + ("…" if len(overview) > 85 else ""))
                        if st.button(
                            "View film",
                            icon=":material/arrow_forward:",
                            width="stretch",
                            key=f"search_open_{movie['id']}_{position}",
                        ):
                            open_movie(
                                movie["id"], from_page="app_pages/search.py", preview=movie
                            )
