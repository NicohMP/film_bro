"""Run with `.venv/bin/streamlit run streamlit_app.py` from the repo root."""

from urllib.parse import quote

import streamlit as st

st.set_page_config(page_title="Film Bro", page_icon=":material/movie:", layout="wide")

GRAIN_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160">
<filter id="grain">
<feTurbulence type="fractalNoise" baseFrequency="0.72" numOctaves="3"
 stitchTiles="stitch"/>
<feColorMatrix type="saturate" values="0"/>
</filter>
<rect width="160" height="160" filter="url(#grain)"/>
</svg>"""

st.html(
    """<style>
    body::after {
        content: "";
        position: fixed;
        inset: 0;
        z-index: 2147483647;
        pointer-events: none;
        background-image: url("__GRAIN_URL__");
        background-size: 160px 160px;
        opacity: 0.13;
        mix-blend-mode: soft-light;
    }

    [class*="st-key-film_card_"] {
        border-radius: 0.65rem;
        background:
            radial-gradient(circle at 5% 0%, rgba(177, 121, 88, 0.10), transparent 58%),
            linear-gradient(145deg, rgba(255, 255, 255, 0.10), transparent 70%);
        box-shadow: 0 8px 24px rgba(40, 24, 18, 0.09),
                    inset 0 1px 0 rgba(255, 255, 255, 0.16);
        transition: transform 180ms ease, box-shadow 180ms ease;
    }

    [class*="st-key-film_card_library_"] {
        overflow: hidden;
        border: 1px solid rgba(119, 83, 68, 0.28);
    }

    [class*="st-key-film_card_library_"] img {
        display: block;
        width: 100%;
        height: auto;
        border-radius: 0;
    }

    [class*="st-key-film_card_library_"] .film-card-footer {
        display: flex;
        align-items: center;
        gap: 0.45rem;
        width: 100%;
        min-width: 0;
        box-sizing: border-box;
        padding: 0.55rem 0.75rem 0.65rem;
        white-space: nowrap;
    }

    [class*="st-key-film_card_library_"] .film-card-meta {
        display: flex;
        align-items: center;
        gap: 0.2rem;
        flex: 1 1 auto;
        min-width: 0;
    }

    [class*="st-key-film_card_library_"] .film-card-director {
        min-width: 0;
        overflow: hidden;
        text-overflow: ellipsis;
        font-size: 0.78rem;
        opacity: 0.85;
    }

    [class*="st-key-film_card_library_"] .film-card-year {
        flex: none;
        font-size: 0.72rem;
        opacity: 0.7;
    }

    [class*="st-key-film_card_library_"] .film-card-liked,
    [class*="st-key-film_card_library_"] .film-card-star {
        flex: none;
        color: #AD8068;
    }

    [class*="st-key-film_card_library_"] .film-card-rating {
        display: inline-flex;
        align-items: center;
        gap: 0.18rem;
        flex: none;
        font-size: 0.8rem;
        font-weight: 700;
    }

    [class*="st-key-film_card_"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 12px 28px rgba(40, 24, 18, 0.13),
                    inset 0 1px 0 rgba(255, 255, 255, 0.20);
    }

    @media (prefers-reduced-motion: reduce) {
        [class*="st-key-film_card_"] { transition: none; }
        [class*="st-key-film_card_"]:hover { transform: none; }
    }
    </style>""".replace("__GRAIN_URL__", f"data:image/svg+xml,{quote(GRAIN_SVG)}")
)

st.session_state.setdefault("notice", None)
st.session_state.setdefault("recommendations", None)
st.session_state.setdefault("search_results", None)
st.session_state.setdefault("search_terms", None)
st.session_state.setdefault("movie_preview", None)
st.session_state.setdefault("movie_return_page", "app_pages/library.py")

page = st.navigation(
    [
        st.Page(
            "app_pages/library.py",
            title="Watched",
            icon=":material/check_circle:",
            default=True,
            help="Browse films you've watched and rated. Open a poster for details.",
        ),
        st.Page(
            "app_pages/watchlist.py",
            title="Watchlist",
            icon=":material/bookmark:",
            help="Browse films saved for later and open a poster for details.",
        ),
        st.Page(
            "app_pages/search.py",
            title="Search",
            icon=":material/search:",
            help="Find films on TMDB, compare matches, and choose one to add to your library.",
        ),
        st.Page(
            "app_pages/recommendations.py",
            title="Recommendations",
            icon=":material/auto_awesome:",
            help="Generate suggestions from your ratings and open any film to learn more.",
        ),
        st.Page(
            "app_pages/import_letterboxd.py",
            title="Import",
            icon=":material/upload_file:",
            help="Upload a Letterboxd ZIP export to add watched films, ratings, and watchlist films.",
        ),
        st.Page(
            "app_pages/movie.py",
            title="Movie",
            icon=":material/info:",
            url_path="movie",
            visibility="hidden",
            help="See a film's poster, overview, ratings, and library actions.",
        ),
    ],
    position="top",
)
page.run()
