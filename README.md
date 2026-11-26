# Film Bro

A personal movie library built with Streamlit.

## Features

- Browse your watched films and watchlist. Like films and rate them out of 10.
- Search TMDB by title and optional release year, then save the film you find.
- Get recommendations based on your highest-rated films.
- Import watched films, ratings, and your watchlist from a Letterboxd ZIP export.

## Run locally

With `uv` installed, add `TMDB_READ_TOKEN=your_token` to `.env` in the repository root and run the following command.

```sh
uv run streamlit run streamlit_app.py
```

## Preview

![Film Bro's watched films shelf](docs/preview.webp)

<details>
<summary>Film details</summary>

![The Amélie detail page showing community and personal ratings, plus library actions](docs/movie-detail.webp)

</details>
