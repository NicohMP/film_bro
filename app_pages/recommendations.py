"""Generate recommendations and open a suggested film."""

import sqlite3

import requests
import streamlit as st

from src.film_bro.app_ui import (
    community_rating,
    open_library,
    open_movie,
    preview_from_movie,
)
from src.film_bro.recommendation import RecommendationService
from src.film_bro.tmdb_client import poster_url

st.title("Recommendations")
st.caption("Suggestions shaped by the films you've rated.")

with open_library() as library:
    has_ratings = any(entry.rating is not None for entry in library.lib_repo.list_all())

    if not has_ratings:
        st.info("Rate at least one watched film to get recommendations.")

    if st.button(
        "Generate recommendations",
        type="primary",
        icon=":material/auto_awesome:",
        disabled=not has_ratings,
        key="generate_recommendations",
    ):
        st.session_state.recommendations = None
        try:
            with st.spinner("Finding films for you…"):
                st.session_state.recommendations = RecommendationService(
                    library.connection
                ).recommend(limit=10, seed_limit=5)
        except requests.RequestException:
            st.error("TMDB could not be reached. Check your connection and try again.")
        except ValueError as error:
            st.error(str(error))
        except RuntimeError:
            st.error("Some film details could not be loaded. Please try again.")
        except (KeyError, TypeError):
            st.error("TMDB returned incomplete film data. Please try again.")
        except sqlite3.Error as error:
            st.error(f"Recommendations could not be generated. {error}")

recommendations = st.session_state.recommendations
if recommendations is not None:
    if not recommendations:
        st.info("No suggestions found yet. Try rating more films.")
    else:
        st.caption(
            f"{len(recommendations)} "
            f"{'film' if len(recommendations) == 1 else 'films'} for you"
        )
        with st.grid("auto", min_column_width=340, gap="small"):
            for rank, recommendation in enumerate(recommendations, start=1):
                movie = recommendation.movie
                preview = preview_from_movie(movie)
                year = (movie.release_date or "")[:4]
                title = movie.title + (f" ({year})" if year else "")
                with st.container(
                    border=True,
                    height="stretch",
                    gap="small",
                    key=f"film_card_recommendation_{movie.id}_{rank}",
                ):
                    poster_col, details_col = st.columns([1, 2.5], gap="small")
                    with poster_col:
                        image_url = poster_url(movie.poster_path)
                        if image_url:
                            st.image(
                                image_url,
                                width="stretch",
                                alt=f"Poster for {movie.title}",
                            )
                        else:
                            st.caption("No poster")
                    with details_col:
                        st.subheader(f"{rank}. {title}")
                        st.caption(
                            f"Match: {recommendation.score:.0%} · "
                            f"Community average: {community_rating(preview)}"
                        )
                        if movie.overview:
                            overview = movie.overview
                            st.write(overview[:85] + ("…" if len(overview) > 85 else ""))
                        if st.button(
                            "View film",
                            icon=":material/arrow_forward:",
                            width="stretch",
                            key=f"recommendation_open_{movie.id}_{rank}",
                        ):
                            open_movie(
                                movie.id,
                                from_page="app_pages/recommendations.py",
                                preview=preview,
                            )
