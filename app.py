"""Flask routes and request validation for TripMate"""
import secrets
import sqlite3
from datetime import date, timedelta

import markupsafe
from flask import Flask, abort, flash
from flask import redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

import config
import db
import trips
import users
from errors import (
    login_error,
    register_error,
    register_error_handlers,
    trip_form_error
)

app = Flask(__name__)
app.secret_key = config.SECRET_KEY

MAX_TRIP_DAYS = 365
PAGE_SIZE = 10

app.config["MAX_TRIP_DAYS"] = MAX_TRIP_DAYS

def require_login():
    """Check that the user is logged in"""
    if "user_id" not in session:
        abort(403)

def set_csrf_token():
    """Ensure the session has a CSRF token"""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)

register_error_handlers(app, set_csrf_token)

def check_csrf():
    """Validate the CSRF token submitted with a form"""
    stored_token = session.get("csrf_token")
    submitted_token = request.form.get("csrf_token", "")
    if not stored_token or not secrets.compare_digest(stored_token, submitted_token):
        abort(403)

@app.template_filter()
def show_lines(content):
    """Escape text and preserve its line breaks"""

    # FLAW 3: Injection Stored XSS (A03:2021)
    # User-controlled HTML is not escaped before being marked as safe

    content = str(content)

    # FIX:
    # content = str(markupsafe.escape(content))

    content = content.replace("\n", "<br/>")
    return markupsafe.Markup(content)

def get_selected_classifications():
    """Validate and return selected classification IDs"""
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
    """Validate the date of a trip"""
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

def get_page(total_count):
    """Calculate the current page and total pages"""
    requested_page = request.args.get("page", default=1, type=int)

    total_pages = max(1, (total_count + PAGE_SIZE - 1) // PAGE_SIZE)

    page = max(1, min(requested_page, total_pages))

    return page, total_pages

@app.route("/")
def index():
    """Display the paginated list of trips"""
    set_csrf_token()

    total_count = trips.count_trips()
    page, total_pages = get_page(total_count)

    all_trips = trips.get_trips(page, PAGE_SIZE)

    return render_template(
        "index.html",
        trips=all_trips,
        page=page,
        total_pages=total_pages
    )

@app.route("/register")
def register():
    """Display the registration form"""
    set_csrf_token()
    return render_template("register.html")

@app.route("/create", methods=["POST"])
def create():
    """Register a new user"""
    check_csrf()
    username = request.form["username"].strip()
    password1 = request.form["password1"]
    password2 = request.form["password2"]

    if not username or len(username) > 20:
        return register_error("Enter a valid username (max 20 characters).", username)

    if not password1:
        return register_error("Password cannot be empty.", username)

    # FLAW 4: Identification and Authentication Failures (A07:2021)
    # The application accepts extremely short passwords because there is no minimum password length

    # FIX:
    # if len(password1) < 15:
    #     return register_error(
    #         "Password must contain at least 15 characters.",
    #         username
    #     )

    if password1 != password2:
        return register_error("Passwords do not match.", username)

    # FLAW 2: Cryptographic Failures (A02:2021)
    # Passwords are stored in plaintext instead of using a secure password hashing algorithm

    password_hash = password1

    # FIX:
    # password_hash = generate_password_hash(password1)

    try:
        sql = "INSERT INTO users (username, password_hash) VALUES (?, ?)"
        db.execute(sql, [username, password_hash])
    except sqlite3.IntegrityError:
        return register_error("Username is already taken.", username, 409)

    flash("Account created successfully. You can now log in.")
    return redirect("/")

@app.route("/login", methods=["POST"])
def login():
    """Authenticate a user"""
    check_csrf()

    username = request.form["username"].strip()
    password = request.form["password"]

    if not username:
        return login_error("Enter your username.")

    if not password:
        return login_error("Enter your password.", username)

    user = users.get_user_by_username(username)

    # FLAW 2: Cryptographic Failures (A02:2021)
    if not user or user["password_hash"] != password:

    # FIX 2:
    # if not user or not check_password_hash(user["password_hash"], password):

        # FLAW 5: Security Logging and Monitoring Failures (A09:2021)
        # Failed login attempts are not recorded as security events

        # FIX 5:
        # app.logger.warning(
        #     "Failed login attempt: username=%r, ip=%s",
        #     username,
        #     request.remote_addr
        # )

        return login_error("Incorrect username or password.", username)

    session["user_id"] = user["id"]
    session["username"] = username

    return redirect("/")

@app.route("/logout", methods=["POST"])
def logout():
    """Log out the current user"""
    check_csrf()
    session.clear()
    return redirect("/")

@app.route("/new_trip")
def new_trip():
    """Display the form for creating a trip"""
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
    """Validate and create a trip"""
    require_login()
    check_csrf()

    start_location = request.form["start_location"].strip()
    destination = request.form["destination"].strip()
    travel_date = request.form["travel_date"]
    seat_count = request.form["seat_count"]
    description = request.form["description"]
    user_id = session["user_id"]

    if not start_location or len(start_location) > 50:
        return trip_form_error("Enter a valid starting location.")

    if not destination or len(destination) > 50:
        return trip_form_error("Enter a valid destination.")

    date_error = validate_trip_date(travel_date)
    if date_error:
        return trip_form_error(date_error)

    try:
        seat_count = int(seat_count)
    except ValueError:
        return trip_form_error("Number of seats must be between 1 and 8.")

    if not 1 <= seat_count <= 8:
        return trip_form_error("Number of seats must be between 1 and 8.")

    if len(description) > 1000:
        return trip_form_error("Description must not exceed 1000 characters.")

    classification_ids = get_selected_classifications()
    if classification_ids is None:
        return trip_form_error("Select a valid travel style and preferences.")

    trips.add_trip(
        start_location,
        destination,
        travel_date,
        seat_count,
        description,
        user_id,
        classification_ids
    )
    flash("Trip created successfully.")
    return redirect("/")

@app.route("/trip/<int:trip_id>")
def show_trip(trip_id):
    """Display the details of a trip"""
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
    """Display or process the trip editing form"""
    require_login()
    trip = trips.get_trip(trip_id)

    if not trip:
        abort(404)

    # FLAW 1: Broken Access Control (A01:2021)
    # The ownership check is missing, allowing users to edit trips created by other users.

    # FIX:
    # if trip["user_id"] != session["user_id"]:
    #     abort(403)

    if request.method in ("GET", "HEAD"):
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

    check_csrf()
    start_location = request.form["start_location"].strip()
    destination = request.form["destination"].strip()
    travel_date = request.form["travel_date"]
    seat_count = request.form["seat_count"]
    description = request.form["description"]

    if not start_location or len(start_location) > 50:
        return trip_form_error("Enter a valid starting location.", trip)

    if not destination or len(destination) > 50:
        return trip_form_error("Enter a valid destination.", trip)

    date_error = validate_trip_date(travel_date)
    if date_error:
        return trip_form_error(date_error, trip)

    try:
        seat_count = int(seat_count)
    except ValueError:
        return trip_form_error("Number of seats must be between 1 and 8.", trip)

    if not 1 <= seat_count <= 8:
        return trip_form_error("Number of seats must be between 1 and 8.", trip)

    participants = trips.get_participants(trip_id)
    if seat_count < len(participants):
        return trip_form_error("There are more participants than the selected number of seats.",
                                trip)

    if len(description) > 1000:
        return trip_form_error("Description must not exceed 1000 characters.", trip)

    classification_ids = get_selected_classifications()
    if classification_ids is None:
        return trip_form_error("Select a valid travel style and preferences.", trip)

    trips.update_trip(
        trip["id"],
        start_location,
        destination,
        travel_date,
        seat_count,
        description,
        classification_ids
    )
    flash("Trip updated successfully.")
    return redirect("/trip/" + str(trip["id"]))

@app.route("/remove_trip/<int:trip_id>", methods=["GET", "POST"])
def remove_trip(trip_id):
    """Display or process trip deletion"""
    require_login()
    trip = trips.get_trip(trip_id)
    if not trip:
        abort(404)

    if trip["user_id"] != session["user_id"]:
        abort(403)

    if request.method in ("GET", "HEAD"):
        set_csrf_token()
        return render_template("remove_trip.html", trip=trip)

    check_csrf()

    if "continue" in request.form:
        trips.remove_trip(trip["id"])
        flash("Trip deleted successfully.")
        return redirect("/")

    return redirect("/trip/" + str(trip["id"]))

@app.route("/search")
def search():
    """Search and paginate trips"""
    start_location = request.args.get("start_location", "").strip()
    destination = request.args.get("destination", "").strip()
    travel_date = request.args.get("travel_date", "").strip()

    searched = bool(request.args)
    results = []
    page = 1
    total_pages = 1

    if searched:
        total_count = trips.count_search_trips(
            start_location,
            destination,
            travel_date
        )

        page, total_pages = get_page(total_count)

        results = trips.search_trips(
            start_location,
            destination,
            travel_date,
            page,
            PAGE_SIZE
        )

    return render_template(
        "search.html",
        results=results,
        searched=searched,
        start_location=start_location,
        destination=destination,
        travel_date=travel_date,
        page=page,
        total_pages=total_pages
    )

@app.route("/user/<int:user_id>")
def show_user(user_id):
    """Display a user's profile and trips"""
    require_login()

    user = users.get_user(user_id)

    if not user:
        abort(404)

    trip_count = users.count_user_trips(user_id)
    page, total_pages = get_page(trip_count)

    user_trips = users.get_user_trips(user_id, page, PAGE_SIZE)

    return render_template(
        "user.html",
        user=user,
        trips=user_trips,
        trip_count=trip_count,
        page=page,
        total_pages=total_pages
    )

@app.route("/join_trip/<int:trip_id>", methods=["POST"])
def join_trip(trip_id):
    """Add the current user to a trip"""
    require_login()
    check_csrf()

    result = trips.add_participant(trip_id, session["user_id"])

    if result == "not_found":
        abort(404)

    if result == "own_trip":
        abort(403)

    messages = {
        "past": "This trip has already started.",
        "already_joined": "You have already joined this trip.",
        "full": "There are no available seats."
    }

    if result in messages:
        flash(messages[result])
        return redirect("/trip/" + str(trip_id))

    flash("You have joined the trip.")
    return redirect("/trip/" + str(trip_id))

@app.route("/leave_trip/<int:trip_id>", methods=["POST"])
def leave_trip(trip_id):
    """Remove the current user from a trip"""
    require_login()
    check_csrf()

    trip = trips.get_trip(trip_id)

    if not trip:
        abort(404)

    removed = trips.remove_participant(trip_id, session["user_id"])

    if not removed:
        flash("You are not participating in this trip.")
    else:
        flash("You have left the trip.")

    return redirect("/trip/" + str(trip_id))
