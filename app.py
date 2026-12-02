import os

import requests
from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, url_for

from data_manager import DataManager
from models import Movie, User, db

load_dotenv()

basedir = os.path.abspath(os.path.dirname(__file__))
OMDB_API_KEY = os.getenv("OMDB_API_KEY")
OMDB_API_URL = "https://www.omdbapi.com/"

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-key")
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{os.path.join(basedir, 'movies.db')}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
data_manager = DataManager()


def _clean_omdb_value(value):
    """Normalize empty or N/A OMDb fields to None."""
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return None if not cleaned or cleaned == "N/A" else cleaned


def _parse_year(raw_year):
    """Extract a four-digit integer year from an OMDb year value."""
    if isinstance(raw_year, int) and not isinstance(raw_year, bool):
        return raw_year
    if not isinstance(raw_year, str):
        return None
    digits = raw_year.strip()[:4]
    return int(digits) if digits.isdigit() else None


def fetch_omdb_movie(title):
    """Fetch movie metadata from OMDb API by title."""
    if not OMDB_API_KEY:
        return None
    try:
        response = requests.get(
            OMDB_API_URL,
            params={"apikey": OMDB_API_KEY, "t": title},
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError):
        return None
    if not isinstance(data, dict) or data.get("Response") != "True":
        return None
    return {
        "name": _clean_omdb_value(data.get("Title")) or title,
        "director": _clean_omdb_value(data.get("Director")),
        "year": _parse_year(data.get("Year")),
        "poster_url": _clean_omdb_value(data.get("Poster")),
    }


@app.route("/")
def index():
    """Render the home page with the list of users."""
    users = data_manager.get_users()
    return render_template("index.html", users=users)


@app.route("/users", methods=["POST"])
def create_user():
    """Create a new user from form input and redirect to the home page."""
    name = request.form.get("name", "").strip()
    if not name:
        flash("User name is required.", "error")
        return redirect(url_for("index"))
    if data_manager.create_user(name) is None:
        flash("Could not create user.", "error")
    return redirect(url_for("index"))


@app.route("/users/<int:user_id>/movies")
def user_movies(user_id):
    """Render the movies page for a specific user."""
    user = db.get_or_404(User, user_id)
    movies = data_manager.get_movies(user.id)
    return render_template("movies.html", user=user, movies=movies)


@app.route("/users/<int:user_id>/movies", methods=["POST"])
def add_movie(user_id):
    """Fetch movie details from OMDb, save the movie, and redirect back."""
    user = db.get_or_404(User, user_id)
    title = request.form.get("title", "").strip()
    if not title:
        flash("Movie title is required.", "error")
        return redirect(url_for("user_movies", user_id=user.id))
    movie_data = fetch_omdb_movie(title)
    if movie_data is None:
        flash(f"Could not find '{title}' in OMDb.", "error")
        return redirect(url_for("user_movies", user_id=user.id))
    movie = Movie()
    movie.name = movie_data["name"]
    movie.director = movie_data["director"]
    movie.year = movie_data["year"]
    movie.poster_url = movie_data["poster_url"]
    movie.user_id = user.id
    if data_manager.add_movie(movie) is None:
        flash("Could not save movie.", "error")
    return redirect(url_for("user_movies", user_id=user.id))


@app.route("/users/<int:user_id>/movies/<int:movie_id>/update", methods=["POST"])
def update_movie(user_id, movie_id):
    """Update a movie title and redirect back to the user's movies page."""
    user = db.get_or_404(User, user_id)
    new_title = request.form.get("new_title", "").strip()
    if not new_title:
        flash("New title is required.", "error")
        return redirect(url_for("user_movies", user_id=user.id))
    existing = db.session.get(Movie, movie_id)
    if existing is not None and existing.user_id != user.id:
        flash("Movie not found for this user.", "error")
        return redirect(url_for("user_movies", user_id=user.id))
    if data_manager.update_movie(movie_id, new_title) is None:
        flash("Could not update movie.", "error")
    return redirect(url_for("user_movies", user_id=user.id))


@app.route("/users/<int:user_id>/movies/<int:movie_id>/delete", methods=["POST"])
def delete_movie(user_id, movie_id):
    """Delete a movie and redirect back to the user's movies page."""
    user = db.get_or_404(User, user_id)
    existing = db.session.get(Movie, movie_id)
    if existing is not None and existing.user_id != user.id:
        flash("Movie not found for this user.", "error")
        return redirect(url_for("user_movies", user_id=user.id))
    if not data_manager.delete_movie(movie_id):
        flash("Could not delete movie.", "error")
    return redirect(url_for("user_movies", user_id=user.id))


@app.errorhandler(404)
def page_not_found(error):
    """Render the custom 404 error page."""
    return render_template("404.html"), 404


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
