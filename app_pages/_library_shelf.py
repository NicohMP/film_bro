"""Shared poster shelf for the watched and watchlist pages."""

from html import escape
from typing import Literal

import streamlit as st

from src.film_bro.app_ui import open_library
from src.film_bro.tmdb_client import poster_url

ShelfStatus = Literal["watched", "watchlist"]
PAGE_SIZE = 12
NO_POSTER_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 300">
<rect width="200" height="300" fill="#604239"/>
<rect x="48" y="84" width="104" height="132" rx="6" fill="none" stroke="#C6A89F" stroke-width="5"/>
<circle cx="79" cy="119" r="10" fill="#C6A89F"/>
<path d="M55 188l35-39 22 23 21-26 12 16" fill="none" stroke="#C6A89F"
 stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
<text x="100" y="247" fill="#F5F1EF" text-anchor="middle" font-size="14"
 font-family="sans-serif" letter-spacing="2">NO POSTER</text>
</svg>"""


def render_shelf(status: ShelfStatus) -> None:
    """Render one library status as its own searchable poster page."""
    watched = status == "watched"
    page_path = "app_pages/library.py" if watched else "app_pages/watchlist.py"
    st.session_state.movie_return_page = page_path

    with st.container(
        horizontal=True, horizontal_alignment="distribute", vertical_alignment="bottom"
    ):
        st.title("Watched films" if watched else "Watchlist", width="content")
        st.page_link(
            "app_pages/search.py",
            label="Find a film",
            icon=":material/add:",
            width="content",
        )
    st.caption(
        "The films you've seen and rated."
        if watched
        else "Films saved for a future watch."
    )

    with open_library() as library:
        items = [
            item for item in library.lib_repo.list_browse_items() if item.status == status
        ]

    if not items:
        st.info(
            "No watched films yet. Search for a film or import your Letterboxd data."
            if watched
            else "Your watchlist is empty. Search for a film to add one."
        )
        st.page_link(
            "app_pages/import_letterboxd.py" if watched else "app_pages/search.py",
            label="Import from Letterboxd" if watched else "Search films",
            icon=":material/upload_file:" if watched else ":material/search:",
        )
        return

    with st.container(horizontal=True, vertical_alignment="bottom", gap="small"):
        search = st.text_input(
            "Search your watched films" if watched else "Search your watchlist",
            type="search",
            placeholder="Find a title",
            width=300,
            key=f"{status}_search",
            persist_state="session",
        )
        sort_order = st.selectbox(
            "Sort by",
            [
                "Title A–Z",
                "Recently added",
                "Your rating" if watched else "Community rating",
                "Newest release",
            ],
            width=220,
            key=f"{status}_sort",
            persist_state="session",
        )

    query = search.strip().casefold()
    visible_items = [item for item in items if query in item.title.casefold()]
    if sort_order == "Recently added":
        visible_items.sort(key=lambda item: (item.created_at, item.id), reverse=True)
    elif sort_order == "Your rating":
        visible_items.sort(
            key=lambda item: (
                item.rating is None,
                -(item.rating or 0),
                item.title.casefold(),
                item.id,
            )
        )
    elif sort_order == "Community rating":
        visible_items.sort(
            key=lambda item: (
                not item.vote_count or item.vote_avg is None,
                -(item.vote_avg or 0),
                item.title.casefold(),
                item.id,
            )
        )
    elif sort_order == "Newest release":
        visible_items.sort(
            key=lambda item: (item.release_date or "", item.id), reverse=True
        )
    else:
        visible_items.sort(key=lambda item: (item.title.casefold(), item.id))

    filters = (query, sort_order)
    filters_key = f"{status}_filters"
    page_key = f"{status}_page"
    if st.session_state.get(filters_key) != filters:
        st.session_state[filters_key] = filters
        st.session_state.pop(page_key, None)

    if not visible_items:
        st.info("No films match that title. Try another search.")
        return

    page_count = (len(visible_items) + PAGE_SIZE - 1) // PAGE_SIZE
    if st.session_state.get(page_key, 1) > page_count:
        st.session_state.pop(page_key, None)
    page = (
        st.pagination(page_count, key=page_key, persist_state="session")
        if page_count > 1
        else 1
    )
    start = (page - 1) * PAGE_SIZE
    page_items = visible_items[start : start + PAGE_SIZE]
    movie_ids = [item.id for item in page_items]
    placeholders = ", ".join("?" for _ in movie_ids)
    with open_library() as library:
        director_names = {
            row["movie_id"]: row["name"]
            for row in library.connection.execute(
                f"""
                SELECT credits.movie_id, people.name
                FROM movie_credits AS credits
                JOIN people ON people.id = credits.person_id
                WHERE credits.role = 'director'
                    AND credits.movie_id IN ({placeholders})
                """,
                movie_ids,
            )
        }
    st.caption(
        f"Showing {start + 1}–{start + len(page_items)} of {len(visible_items)} films"
    )

    with st.grid(5, min_column_width=220, gap="small"):
        for item in page_items:
            year = (item.release_date or "")[:4] or "Year unknown"
            director = director_names.get(item.id) or "Director unavailable"
            if watched:
                rating = str(item.rating) if item.rating is not None else "—"
            else:
                rating = (
                    f"{item.vote_avg:.1f}"
                    if item.vote_count and item.vote_avg is not None
                    else "—"
                )

            with st.container(
                border=False,
                height="stretch",
                gap=None,
                key=f"film_card_library_{status}_{item.id}",
            ):
                st.image(
                    poster_url(item.poster_path) or NO_POSTER_SVG,
                    width="stretch",
                    link=f"/movie?id={item.id}&from={status}",
                    alt=(
                        f"Poster for {item.title}; open film details"
                        if item.poster_path
                        else f"Open details for {item.title}; no poster available"
                    ),
                )
                liked_icon = (
                    '<span class="film-card-liked" aria-label="Liked" title="Liked">♥</span>'
                    if item.liked
                    else ""
                )
                star_icon = (
                    '<span class="film-card-star" aria-hidden="true">★</span>'
                    if rating != "—"
                    else ""
                )
                rating_label = f"Rating {rating}" if rating != "—" else "Not rated"
                st.html(
                    '<div class="film-card-footer">'
                    '<span class="film-card-meta">'
                    f'{liked_icon}'
                    f'<span class="film-card-director" title="{escape(director)}">'
                    f'{escape(director)}</span>'
                    f'<span class="film-card-year">· {escape(year)}</span>'
                    '</span>'
                    f'<span class="film-card-rating" aria-label="{escape(rating_label)}">'
                    f'{star_icon}{escape(rating)}</span>'
                    '</div>'
                )
