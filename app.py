import sqlite3
from flask import Flask, abort, flash
from flask import redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash
import config
import db
import trips
import users
import secrets
from datetime import date, timedelta
import markupsafe

app = Flask(__name__)
app.secret_key = config.secret_key

MAX_TRIP_DAYS = 365

def require_login():
    if "user_id" not in session:
        abort(403)

def set_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)

def check_csrf():
    stored_token = session.get("csrf_token")
    submitted_token = request.form.get("csrf_token", "")
    if not stored_token or not secrets.compare_digest(stored_token, submitted_token):
        abort(403)

@app.template_filter()
def show_lines(content):
    content = str(markupsafe.escape(content))
    content = content.replace("\n", "<br/>")
    return markupsafe.Markup(content)

def get_selected_classifications():
    styles = request.form.getlist("style")
    preferences = request.form.getlist("preference")

    if len(styles) != 1:
        return None

    if len(preferences) != len(set(preferences)):
        return None

    options = trips.get_classifications()

    allowed_styles = {
        str(option["id"]) for option in options
        if option["category"] == "style"
    }
    allowed_preferences = {
        str(option["id"]) for option in options
        if option["category"] == "preference"
    }

    if styles[0] not in allowed_styles:
        return None

    if not set(preferences).issubset(allowed_preferences):
        return None

    return [int(value) for value in styles + preferences]

def validate_trip_date(value):
    try:
        trip_date = date.fromisoformat(value)
    except ValueError:
        return "ERROR: invalid date"

    if trip_date.isoformat() != value:
        return "ERROR: invalid date"

    today = date.today()

    if trip_date < today:
        return "ERROR: trip date cannot be in the past"

    if trip_date > today + timedelta(days=MAX_TRIP_DAYS):
        return "ERROR: trip date is too far in the future"

    return None

@app.route("/")
def index():
    set_csrf_token()
    all_trips = trips.get_trips()
    return render_template("index.html", trips=all_trips)

@app.route("/register")
def register():
    set_csrf_token()
    return render_template("register.html")

@app.route("/create", methods=["POST"])
def create():
    check_csrf()
    username = request.form["username"].strip()
    password1 = request.form["password1"]
    password2 = request.form["password2"]

    if not username or len(username) > 50:
        return "ERROR: invalid username", 400
    if not password1:
        return "ERROR: password cannot be empty", 400

    if password1 != password2:
        return "ERROR: passwords are not the same", 400

    password_hash = generate_password_hash(password1)

    try:
        sql = "INSERT INTO users (username, password_hash) VALUES (?, ?)"
        db.execute(sql, [username, password_hash])
    except sqlite3.IntegrityError:
        return "ERROR: username is already taken", 409

    flash("Account created successfully. You can now log in.")
    return redirect("/")

@app.route("/login", methods=["POST"])
def login():
    check_csrf()
    username = request.form["username"].strip()
    password = request.form["password"]

    if not username:
        return "ERROR: enter your username", 400

    if not password:
        return "ERROR: enter your password", 400

    user = users.get_user_by_username(username)

    if not user:
        return "ERROR: username does not exist", 400

    user_id = user["id"]
    password_hash = user["password_hash"]

    if check_password_hash(password_hash, password):
        session.clear()
        session["user_id"] = user_id
        session["username"] = username
        session["csrf_token"] = secrets.token_hex(32)
        return redirect("/")
    else:
        return "ERROR: incorrect password", 400

@app.route("/logout", methods=["POST"])
def logout():
    check_csrf()
    session.clear()
    return redirect("/")

@app.route("/new_trip")
def new_trip():
    require_login()
    set_csrf_token()

    classifications = trips.get_classifications()
    today = date.today()
    max_date = today + timedelta(days=MAX_TRIP_DAYS)

    return render_template(
        "new_trip.html",
        classifications=classifications,
        today=today.isoformat(),
        max_date=max_date.isoformat()
)

@app.route("/create_trip", methods=["POST"])
def create_trip():
    require_login()
    check_csrf()

    start_location = request.form["start_location"].strip()
    destination = request.form["destination"].strip()
    travel_date = request.form["travel_date"]
    seat_count = request.form["seat_count"]
    description = request.form["description"]
    user_id = session["user_id"]

    if not start_location or len(start_location) > 50:
        return "ERROR: invalid starting location", 400

    if not destination or len(destination) > 50:
        return "ERROR: invalid destination", 400

    date_error = validate_trip_date(travel_date)
    if date_error:
        return date_error, 400

    try:
        seat_count = int(seat_count)
    except ValueError:
        return "ERROR: invalid number of seats", 400

    if not 1 <= seat_count <= 8:
        return "ERROR: invalid number of seats", 400

    if len(description) > 1000:
        return "ERROR: description is too long", 400

    classification_ids = get_selected_classifications()
    if classification_ids is None:
        return "ERROR: invalid trip classifications", 400

    trips.add_trip(
        start_location,
        destination,
        travel_date,
        seat_count,
        description,
        user_id,
        classification_ids
    )
    return redirect("/")

@app.route("/trip/<int:trip_id>")
def show_trip(trip_id):
    require_login()
    set_csrf_token()
    trip = trips.get_trip(trip_id)

    if not trip:
        abort(404)

    selected = trips.get_trip_classifications(trip_id)
    style = "Not specified"
    preferences = []
    participants = trips.get_participants(trip_id)

    for item in selected:
        if item["category"] == "style":
            style = item["name"]
        if item["category"] == "preference":
            preferences.append(item["name"])

    seats_left = trip["seat_count"] - len(participants)
    trip_is_past = trip["travel_date"] < date.today().isoformat()

    has_joined = False

    if "user_id" in session:
        for user in participants:
            if user["id"] == session["user_id"]:
                has_joined = True

    return render_template(
        "trip.html", trip=trip,
        style=style, preferences=preferences,
        participants=participants,
        seats_left=seats_left,
        has_joined=has_joined,
        trip_is_past=trip_is_past
    )

@app.route("/edit_trip/<int:trip_id>", methods=["GET", "POST"])
def edit_trip(trip_id):
    require_login()
    trip = trips.get_trip(trip_id)

    if not trip:
        abort(404)

    if trip["user_id"] != session["user_id"]:
        abort(403)

    if request.method == "GET":
        set_csrf_token()
        classifications = trips.get_classifications()
        selected = trips.get_trip_classifications(trip_id)
        selected_ids = [item["id"] for item in selected]
        today = date.today()
        max_date = today + timedelta(days=MAX_TRIP_DAYS)

        return render_template(
            "edit_trip.html",
            trip=trip,
            classifications=classifications,
            selected_ids=selected_ids,
            today=today.isoformat(),
            max_date=max_date.isoformat()
        )

    if request.method == "POST":
        check_csrf()
        start_location = request.form["start_location"].strip()
        destination = request.form["destination"].strip()
        travel_date = request.form["travel_date"]
        seat_count = request.form["seat_count"]
        description = request.form["description"]

        if not start_location or len(start_location) > 50:
            return "ERROR: invalid starting location",

        if not destination or len(destination) > 50:
            return "ERROR: invalid destination", 400

        date_error = validate_trip_date(travel_date)
        if date_error:
            return date_error, 400

        try:
            seat_count = int(seat_count)
        except ValueError:
            return "ERROR: invalid number of seats", 400

        if not 1 <= seat_count <= 8:
            return "ERROR: invalid number of seats", 400

        participants = trips.get_participants(trip_id)
        if seat_count < len(participants):
            return "ERROR: not enough seats for current passengers", 400

        if len(description) > 1000:
            return "ERROR: description is too long", 400

        classification_ids = get_selected_classifications()
        if classification_ids is None:
            return "ERROR: invalid trip classifications", 400

        trips.update_trip(
            trip["id"],
            start_location,
            destination,
            travel_date,
            seat_count,
            description,
            classification_ids
        )

        return redirect("/trip/" + str(trip["id"]))

@app.route("/remove_trip/<int:trip_id>", methods=["GET", "POST"])
def remove_trip(trip_id):
    require_login()
    trip = trips.get_trip(trip_id)
    if not trip:
        abort(404)

    if trip["user_id"] != session["user_id"]:
        abort(403)

    if request.method == "GET":
        set_csrf_token()
        return render_template("remove_trip.html", trip=trip)

    if request.method == "POST":
        check_csrf()
        if "continue" in request.form:
            trips.remove_trip(trip["id"])

        return redirect("/")

@app.route("/search", methods=["GET", "POST"])
def search():
    if request.method == "GET":
        set_csrf_token()
        return render_template("search.html")

    if request.method == "POST":
        check_csrf()
        start_location = request.form["start_location"]
        destination = request.form["destination"]
        travel_date = request.form["travel_date"]

        results = trips.search_trips(
            start_location,
            destination,
            travel_date
        )
        return render_template("search.html", results=results)

@app.route("/user/<int:user_id>")
def show_user(user_id):
    require_login()
    user = users.get_user(user_id)

    if not user:
        abort(404)

    user_trips = users.get_user_trips(user_id)
    trip_count = len(user_trips)

    return render_template("user.html", user=user, trips=user_trips, trip_count=trip_count)

@app.route("/join_trip/<int:trip_id>", methods=["POST"])
def join_trip(trip_id):
    require_login()
    check_csrf()

    result = trips.add_participant(trip_id, session["user_id"])

    if result == "not_found":
        return "ERROR: trip not found", 404

    if result == "own_trip":
        return "ERROR: cannot join your own trip", 403

    if result == "past":
        return "ERROR: trip has already started", 409

    if result == "already_joined":
        return "ERROR: already joined", 409

    if result == "full":
        return "ERROR: no available seats", 409

    return redirect("/trip/" + str(trip_id))

@app.route("/leave_trip/<int:trip_id>", methods=["POST"])
def leave_trip(trip_id):
    require_login()
    check_csrf()

    trip = trips.get_trip(trip_id)

    if not trip:
        abort(404)

    removed = trips.remove_participant(trip_id, session["user_id"])

    if not removed:
        return "ERROR: not participating in this trip", 409

    return redirect("/trip/" + str(trip_id))
