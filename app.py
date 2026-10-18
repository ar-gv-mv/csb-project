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
PAGE_SIZE = 10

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

def get_page(total_count):
    requested_page = request.args.get("page", default=1, type=int)

    total_pages = max(1, (total_count + PAGE_SIZE - 1) // PAGE_SIZE)

    page = max(1, min(requested_page, total_pages))

    return page, total_pages

def show_http_error(message, status):
    set_csrf_token()
    return render_template(
        "index.html",
        trips=trips.get_trips(),
        page_error=message
    ), status

@app.errorhandler(403)
def forbidden(_error):
    return show_http_error("403 Forbidden: You do not have permission to access this page.", 403)

@app.errorhandler(404)
def not_found(_error):
    return show_http_error("404 Not Found: The requested page does not exist.", 404)

@app.route("/")
def index():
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

def register_error(message, username, status=400):
    return render_template(
        "register.html",
        error=message,
        username=username
    ), status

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

    if not username or len(username) > 20:
        return register_error("Enter a valid username (max 20 characters).", username)

    if not password1:
        return register_error("Password cannot be empty.", username)

    if password1 != password2:
        return register_error("Passwords do not match.", username)

    password_hash = generate_password_hash(password1)

    try:
        sql = "INSERT INTO users (username, password_hash) VALUES (?, ?)"
        db.execute(sql, [username, password_hash])
    except sqlite3.IntegrityError:
        return register_error("Username is already taken.", username, 409)

    flash("Account created successfully. You can now log in.")
    return redirect("/")

def login_error(message, username=""):
    return render_template(
        "index.html",
        trips=trips.get_trips(),
        login_error=message,
        login_username=username
    ), 400

def trip_form_error(message, trip=None):
    if message.startswith("ERROR: "):
        message = message[7:]

    template = "edit_trip.html" if trip is not None else "new_trip.html"
    today = date.today()

    return render_template(
        template,
        error=message,
        form=request.form,
        trip=trip,
        classifications=trips.get_classifications(),
        selected_values=(request.form.getlist("style") + request.form.getlist("preference")),
        today=today.isoformat(),
        max_date=(today + timedelta(days=MAX_TRIP_DAYS)).isoformat()
    ), 400

@app.route("/login", methods=["POST"])
def login():
    check_csrf()

    username = request.form["username"].strip()
    password = request.form["password"]

    if not username:
        return login_error("Enter your username.")

    if not password:
        return login_error("Enter your password.", username)

    user = users.get_user_by_username(username)

    if not user or not check_password_hash(user["password_hash"], password):
        return login_error("Incorrect username or password.", username)

    session["user_id"] = user["id"]
    session["username"] = username

    return redirect("/")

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
            return trip_form_error("There are more participants than the selected number of seats.", trip)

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
            flash("Trip deleted successfully.")
            return redirect("/")

        return redirect("/trip/" + str(trip["id"]))

@app.route("/search")
def search():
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
