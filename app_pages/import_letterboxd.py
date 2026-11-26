"""Upload a Letterboxd export and import it into the film library."""

import sqlite3

import requests
import streamlit as st

from src.film_bro.app_ui import open_library
from src.film_bro.import_letterboxd import import_letterboxd_data, load_letterboxd_zip

st.title("Import from Letterboxd")
st.caption("Bring your watched films, star ratings, and watchlist into Film Bro.")

with st.container(width=850):
    st.markdown(
        "Export your data from Letterboxd, then drop the downloaded ZIP file below. "
        "Film Bro will check its contents before importing anything."
    )
    uploaded_file = st.file_uploader(
        "Letterboxd export ZIP",
        type="zip",
        max_upload_size=50,
        key="letterboxd_zip",
        help="Use the original ZIP export; you do not need to extract its CSV files.",
    )

    if uploaded_file is None:
        st.info("Drop a Letterboxd ZIP export here to preview its films.")
        st.stop()

    try:
        data = load_letterboxd_zip(uploaded_file)
    except (ValueError, RuntimeError, NotImplementedError) as error:
        st.error(str(error))
        st.stop()

    st.subheader("Ready to import")
    with st.container(horizontal=True, gap="small"):
        st.metric("Watched films", len(data.watched), border=True)
        st.metric("Star ratings", data.rated_count, border=True)
        st.metric("Watchlist films", len(data.watchlist), border=True)
    st.caption(
        "Films already in your library keep their edits. Watchlisted films that "
        "you have watched become watched. Matching films through TMDB can take "
        "a while for a large export."
    )

    total = len(data.watched) + len(data.watchlist)
    if total == 0:
        st.info("This export has no watched or watchlist films to import.")
        st.stop()

    if st.button(
        "Import films",
        type="primary",
        icon=":material/upload_file:",
        key="letterboxd_import",
    ):
        progress = st.progress(0, text="Matching films with TMDB…")

        def update_progress(done: int, count: int) -> None:
            progress.progress(done / count, text=f"Processed {done} of {count} films")

        try:
            with open_library() as library:
                result = import_letterboxd_data(
                    library.connection, data=data, on_progress=update_progress
                )
        except requests.RequestException:
            st.error(
                "TMDB could not be reached. Some films may have been imported; "
                "you can safely retry this export."
            )
            st.stop()
        except (ValueError, KeyError, LookupError, sqlite3.Error) as error:
            st.error(
                f"The import stopped: {error}. Some films may have been imported; "
                "you can safely retry this export."
            )
            st.stop()
        finally:
            progress.empty()

        st.success(
            f"Added {result.watched_added} watched "
            f"{'film' if result.watched_added == 1 else 'films'} and "
            f"{result.watchlist_added} watchlist "
            f"{'film' if result.watchlist_added == 1 else 'films'}; "
            f"promoted {result.promoted} watchlisted "
            f"{'film' if result.promoted == 1 else 'films'}. "
            f"Already in your library: {result.already_present}."
        )
        if result.unmatched:
            st.warning(
                f"Could not match {len(result.unmatched)} films on TMDB: "
                + ", ".join(result.unmatched[:5])
                + ("…" if len(result.unmatched) > 5 else "")
            )
        st.page_link(
            "app_pages/library.py",
            label="View watched films",
            icon=":material/check_circle:",
        )
        st.page_link(
            "app_pages/watchlist.py",
            label="View watchlist",
            icon=":material/bookmark:",
        )
