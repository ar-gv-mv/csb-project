"""Error handlers and form error responses for TripMate."""

from datetime import date, timedelta
from flask import current_app, render_template, request
import trips

def show_http_error(message, status):
    """Display an error message with the given HTTP status code."""
    return render_template(
        "index.html",
        trips=trips.get_trips(),
        page_error=message
    ), status

def register_error_handlers(app, set_csrf_token):
    """Register HTTP error handlers for the Flask application."""

    @app.errorhandler(403)
    def forbidden(_error):
        """Handle HTTP 403 Forbidden errors."""
        set_csrf_token()
        return show_http_error(
            "403 Forbidden: You do not have permission to access this page.",
            403
        )

    @app.errorhandler(404)
    def not_found(_error):
        """Handle HTTP 404 Not Found errors."""
        set_csrf_token()
        return show_http_error(
            "404 Not Found: The requested page does not exist.",
            404
        )

def register_error(message, username, status=400):
    """Display a registration error."""
    return render_template(
        "register.html",
        error=message,
        username=username
    ), status

def login_error(message, username=""):
    """Display a login error on the home page."""
    return render_template(
        "index.html",
        trips=trips.get_trips(),
        login_error=message,
        login_username=username
    ), 400

def trip_form_error(message, trip=None):
    """Display a trip form validation error."""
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
        selected_values=(
            request.form.getlist("style")
            + request.form.getlist("preference")
        ),
        today=today.isoformat(),
        max_date=(
            today + timedelta(
                days=current_app.config["MAX_TRIP_DAYS"]
            )
        ).isoformat()
    ), 400
