from sqlalchemy.exc import SQLAlchemyError

from models import Movie, User, db


class DataManager:
    """Handles database operations for users and movies."""

    def _commit(self):
        """Commit the current session and roll back on error."""
        try:
            db.session.commit()
            return True
        except SQLAlchemyError:
            db.session.rollback()
            return False

    def _fetch_all(self, statement):
        """Execute a select statement and return all scalar results."""
        try:
            return list(db.session.scalars(statement).all())
        except SQLAlchemyError:
            db.session.rollback()
            return []

    def _get_by_id(self, model, record_id):
        """Fetch a record by primary key, returning None on invalid id or error."""
        if record_id is None:
            return None
        try:
            return db.session.get(model, record_id)
        except SQLAlchemyError:
            db.session.rollback()
            return None

    def create_user(self, name):
        """Create and persist a new user."""
        if not isinstance(name, str) or not name.strip():
            return None
        user = User()
        user.name = name.strip()
        db.session.add(user)
        return user if self._commit() else None

    def get_users(self):
        """Return all users."""
        return self._fetch_all(db.select(User))

    def get_movies(self, user_id):
        """Return all movies belonging to a user."""
        if user_id is None:
            return []
        return self._fetch_all(db.select(Movie).filter_by(user_id=user_id))

    def add_movie(self, movie):
        """Persist a new movie."""
        if not isinstance(movie, Movie):
            return None
        if not isinstance(movie.name, str) or not movie.name.strip():
            return None
        movie.name = movie.name.strip()
        if movie.user is None:
            if movie.user_id is None or self._get_by_id(User, movie.user_id) is None:
                return None
        db.session.add(movie)
        return movie if self._commit() else None

    def update_movie(self, movie_id, new_title):
        """Update the title of an existing movie."""
        if not isinstance(new_title, str) or not new_title.strip():
            return None
        movie = self._get_by_id(Movie, movie_id)
        if movie is None:
            return None
        movie.name = new_title.strip()
        return movie if self._commit() else None

    def delete_movie(self, movie_id):
        """Delete an existing movie."""
        movie = self._get_by_id(Movie, movie_id)
        if movie is None:
            return False
        db.session.delete(movie)
        return self._commit()
