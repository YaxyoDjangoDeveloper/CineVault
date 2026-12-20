import os
import re
import uuid
from functools import wraps
from urllib.parse import parse_qs, urlparse

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from sqlalchemy import func, or_, select
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

import config
from models import Base, Movie, SessionLocal, User, engine

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH

UPLOAD_FOLDER = config.UPLOAD_FOLDER
ALLOWED_EXTENSIONS = config.ALLOWED_EXTENSIONS

os.makedirs("instance", exist_ok=True)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

YOUTUBE_DOMAINS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}
YOUTUBE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{6,20}$")

GENRE_CHOICES = [
    "Action",
    "Adventure",
    "Animation",
    "Comedy",
    "Crime",
    "Documentary",
    "Drama",
    "Fantasy",
    "Horror",
    "Mystery",
    "Romance",
    "Sci-Fi",
    "Thriller",
]


def allowed_file(filename):
    """Rasm kengaytmasini tekshirish."""
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def save_poster(file_storage):
    """Posterni xavfsiz va takrorlanmas nom bilan static/uploads/ papkasiga saqlash."""
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_file(file_storage.filename):
        return None

    safe_name = secure_filename(file_storage.filename)
    if not safe_name or "." not in safe_name:
        ext = file_storage.filename.rsplit(".", 1)[1].lower()
        safe_name = f"poster.{ext}"

    unique_name = f"{uuid.uuid4().hex[:12]}_{safe_name}"
    file_storage.save(os.path.join(UPLOAD_FOLDER, unique_name))
    return unique_name


def delete_poster_file(filename):
    """Eski poster faylini o'chirish."""
    if not filename:
        return
    file_path = os.path.join(UPLOAD_FOLDER, os.path.basename(filename))
    if os.path.isfile(file_path):
        os.remove(file_path)


def extract_youtube_embed_url(url):
    """YouTube havolasidan xavfsiz embed URL ajratib olish."""
    if not url:
        return None
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        return None

    host = parsed.netloc.lower()
    if host not in YOUTUBE_DOMAINS:
        return None

    video_id = None
    path_parts = [part for part in parsed.path.split("/") if part]

    if host == "youtu.be":
        if path_parts:
            video_id = path_parts[0]
    else:
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        elif len(path_parts) >= 2 and path_parts[0] in {"embed", "shorts", "live"}:
            video_id = path_parts[1]

    if video_id and YOUTUBE_ID_PATTERN.match(video_id):
        return f"https://www.youtube.com/embed/{video_id}"
    return None


def validate_movie_form(form, file_storage):
    """Forma ma'lumotlarini server tomonida tekshirish."""
    errors = {}

    title = form.get("title", "").strip()
    description = form.get("description", "").strip()
    genre = form.get("genre", "").strip()
    release_year_raw = form.get("release_year", "").strip()
    rating_raw = form.get("rating", "").strip()
    trailer_url = form.get("trailer_url", "").strip()

    if not title:
        errors["title"] = "Kino nomi kiritilishi shart."
    elif len(title) > 200:
        errors["title"] = "Kino nomi 200 ta belgidan oshmasligi kerak."

    if len(genre) > 100:
        errors["genre"] = "Janr nomi 100 ta belgidan oshmasligi kerak."

    release_year = None
    if release_year_raw:
        try:
            release_year = int(release_year_raw)
            if release_year < 1888 or release_year > 2100:
                errors["release_year"] = "Yil 1888 va 2100 oralig'ida bo'lishi kerak."
        except ValueError:
            errors["release_year"] = "Chiqqan yili butun son bo'lishi kerak."

    rating = None
    if rating_raw:
        try:
            rating = round(float(rating_raw), 1)
            if rating < 0 or rating > 10:
                errors["rating"] = "Reyting 0 dan 10 gacha bo'lishi kerak."
        except ValueError:
            errors["rating"] = "Reyting raqam ko'rinishida bo'lishi kerak."

    if trailer_url:
        if len(trailer_url) > 500:
            errors["trailer_url"] = "Trailer havolasi juda uzun."
        elif not extract_youtube_embed_url(trailer_url):
            errors["trailer_url"] = (
                "Faqat to'g'ri YouTube havolasi kiriting "
                "(masalan: https://www.youtube.com/watch?v=... yoki https://youtu.be/...)."
            )

    if file_storage and file_storage.filename:
        if not allowed_file(file_storage.filename):
            errors["poster"] = (
                "Faqat JPG, JPEG, PNG yoki WEBP formatidagi rasmlarga ruxsat beriladi."
            )

    cleaned = {
        "title": title,
        "description": description or None,
        "genre": genre or None,
        "release_year": release_year,
        "rating": rating,
        "trailer_url": trailer_url or None,
    }
    return cleaned, errors


def login_required(view):
    """Tizimga kirmagan foydalanuvchini login sahifasiga yo'naltirish."""
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash("Davom etish uchun tizimga kiring.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(**kwargs)

    return wrapped_view


def admin_required(view):
    """Faqat admin foydalanuvchilarga ruxsat berish."""
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash("Davom etish uchun tizimga kiring.", "warning")
            return redirect(url_for("login", next=request.path))
        if not g.user.is_admin:
            abort(403)
        return view(**kwargs)

    return wrapped_view


def seed_default_admin():
    """Bazada admin bo'lmasa, standart admin hisobini yaratish."""
    with SessionLocal() as db:
        existing_admin = db.scalar(select(User).where(User.role == "admin"))
        if not existing_admin:
            admin_user = User(username=config.ADMIN_USERNAME, role="admin")
            admin_user.set_password(config.ADMIN_PASSWORD)
            db.add(admin_user)
            db.commit()


Base.metadata.create_all(bind=engine)
seed_default_admin()


@app.before_request
def before_request():
    g.db = SessionLocal()
    user_id = session.get("user_id")
    g.user = g.db.get(User, user_id) if user_id else None


@app.teardown_request
def teardown_request(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@app.context_processor
def inject_user():
    return {"current_user": g.user}


@app.route("/media/<path:filename>")
def media(filename):
    return send_from_directory(UPLOAD_FOLDER, os.path.basename(filename))


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = g.db.scalar(select(User).where(User.username == username))

        if user is None or not user.check_password(password):
            flash("Login yoki parol noto'g'ri.", "danger")
            return render_template("login.html", username=username)

        session.clear()
        session["user_id"] = user.id
        flash(f"Xush kelibsiz, {user.username}!", "success")

        next_url = request.args.get("next", "")
        if next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        return redirect(url_for("index"))

    return render_template("login.html", username="")


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user is not None:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        errors = {}

        if not username:
            errors["username"] = "Foydalanuvchi nomi kiritilishi shart."
        elif len(username) < 3 or len(username) > 80:
            errors["username"] = "Foydalanuvchi nomi 3 dan 80 tagacha belgidan iborat bo'lishi kerak."
        elif not re.match(r"^[A-Za-z0-9_]+$", username):
            errors["username"] = "Faqat harf, raqam va pastki chiziq (_) ishlatish mumkin."
        elif g.db.scalar(select(User).where(User.username == username)):
            errors["username"] = "Bu foydalanuvchi nomi band."

        if not password or len(password) < 6:
            errors["password"] = "Parol kamida 6 ta belgidan iborat bo'lishi kerak."

        if password != confirm_password:
            errors["confirm_password"] = "Parollar mos kelmadi."

        if errors:
            return render_template("register.html", username=username, errors=errors)

        new_user = User(username=username, role="user")
        new_user.set_password(password)
        g.db.add(new_user)
        g.db.commit()

        flash("Ro'yxatdan o'tish muvaffaqiyatli yakunlandi! Endi tizimga kiring.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", username="", errors={})


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Tizimdan chiqdingiz.", "info")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def index():
    total_movies = g.db.scalar(select(func.count(Movie.id))) or 0
    avg_rating = g.db.scalar(select(func.avg(Movie.rating)))
    avg_rating_display = round(avg_rating, 1) if avg_rating is not None else 0.0

    recent_movies = g.db.scalars(
        select(Movie).order_by(Movie.created_at.desc()).limit(4)
    ).all()

    return render_template(
        "index.html",
        total_movies=total_movies,
        avg_rating=avg_rating_display,
        recent_movies=recent_movies,
    )


@app.route("/movies")
@login_required
def movies():
    search_query = request.args.get("q", "").strip()
    selected_genre = request.args.get("genre", "").strip()
    sort_by = request.args.get("sort", "newest").strip()

    stmt = select(Movie)

    if search_query:
        pattern = f"%{search_query}%"
        conditions = [
            Movie.title.ilike(pattern),
            Movie.description.ilike(pattern),
            Movie.genre.ilike(pattern),
        ]
        if search_query.isdigit():
            conditions.append(Movie.release_year == int(search_query))
        stmt = stmt.where(or_(*conditions))

    if selected_genre:
        stmt = stmt.where(Movie.genre == selected_genre)

    if sort_by == "rating_desc":
        stmt = stmt.order_by(Movie.rating.desc().nullslast(), Movie.created_at.desc())
    elif sort_by == "rating_asc":
        stmt = stmt.order_by(Movie.rating.asc().nullslast(), Movie.created_at.desc())
    elif sort_by == "title_asc":
        stmt = stmt.order_by(Movie.title.asc())
    elif sort_by == "oldest":
        stmt = stmt.order_by(Movie.created_at.asc())
    else:
        stmt = stmt.order_by(Movie.created_at.desc())

    movie_list = g.db.scalars(stmt).all()

    genres = g.db.scalars(
        select(Movie.genre)
        .where(Movie.genre.is_not(None), Movie.genre != "")
        .distinct()
        .order_by(Movie.genre.asc())
    ).all()

    return render_template(
        "movies.html",
        movies=movie_list,
        genres=genres,
        search_query=search_query,
        selected_genre=selected_genre,
        sort_by=sort_by,
    )


@app.route("/movies/add", methods=["GET", "POST"])
@admin_required
def add_movie():
    if request.method == "POST":
        poster_file = request.files.get("poster")
        cleaned, errors = validate_movie_form(request.form, poster_file)

        if errors:
            return render_template(
                "movie_form.html",
                mode="add",
                movie=None,
                form_data=request.form,
                errors=errors,
                genre_choices=GENRE_CHOICES,
            )

        poster_filename = save_poster(poster_file)

        new_movie = Movie(
            title=cleaned["title"],
            description=cleaned["description"],
            genre=cleaned["genre"],
            release_year=cleaned["release_year"],
            rating=cleaned["rating"],
            poster_filename=poster_filename,
            trailer_url=cleaned["trailer_url"],
        )
        g.db.add(new_movie)
        g.db.commit()

        flash(f'"{new_movie.title}" kolleksiyaga muvaffaqiyatli qo\'shildi!', "success")
        return redirect(url_for("movies"))

    return render_template(
        "movie_form.html",
        mode="add",
        movie=None,
        form_data={},
        errors={},
        genre_choices=GENRE_CHOICES,
    )


@app.route("/movies/<int:id>")
@login_required
def movie_detail(id):
    movie = g.db.get(Movie, id)
    if movie is None:
        abort(404)
    embed_url = extract_youtube_embed_url(movie.trailer_url)
    return render_template(
        "movie_detail.html",
        movie=movie,
        embed_url=embed_url,
    )


@app.route("/movies/<int:id>/edit", methods=["GET", "POST"])
@admin_required
def edit_movie(id):
    movie = g.db.get(Movie, id)
    if movie is None:
        abort(404)

    if request.method == "POST":
        poster_file = request.files.get("poster")
        cleaned, errors = validate_movie_form(request.form, poster_file)

        if errors:
            return render_template(
                "movie_form.html",
                mode="edit",
                movie=movie,
                form_data=request.form,
                errors=errors,
                genre_choices=GENRE_CHOICES,
            )

        if poster_file and poster_file.filename:
            new_poster = save_poster(poster_file)
            if new_poster:
                delete_poster_file(movie.poster_filename)
                movie.poster_filename = new_poster

        movie.title = cleaned["title"]
        movie.description = cleaned["description"]
        movie.genre = cleaned["genre"]
        movie.release_year = cleaned["release_year"]
        movie.rating = cleaned["rating"]
        movie.trailer_url = cleaned["trailer_url"]

        g.db.commit()
        flash(f'"{movie.title}" ma\'lumotlari yangilandi.', "success")
        return redirect(url_for("movie_detail", id=movie.id))

    return render_template(
        "movie_form.html",
        mode="edit",
        movie=movie,
        form_data={},
        errors={},
        genre_choices=GENRE_CHOICES,
    )


@app.route("/movies/<int:id>/delete", methods=["POST"])
@admin_required
def delete_movie(id):
    movie = g.db.get(Movie, id)
    if movie is None:
        abort(404)
    title = movie.title
    delete_poster_file(movie.poster_filename)
    g.db.delete(movie)
    g.db.commit()
    flash(f'"{title}" kolleksiyadan o\'chirildi.', "info")
    return redirect(url_for("movies"))


@app.errorhandler(403)
def forbidden(error):
    return render_template("403.html"), 403


@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


@app.errorhandler(500)
def internal_server_error(error):
    if "db" in g:
        g.db.rollback()
    return render_template("500.html"), 500


@app.errorhandler(RequestEntityTooLarge)
def file_too_large(error):
    flash("Yuklangan rasm hajmi 5 MB dan oshmasligi kerak.", "danger")
    return redirect(request.referrer or url_for("movies"))


if __name__ == "__main__":
    app.run(debug=True)
