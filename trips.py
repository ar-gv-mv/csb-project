"""Database operations for trips and participation"""
import sqlite3
from datetime import date
import db

def get_trips(page=1, page_size=10):
    """Return a paginated list of trips"""
    sql = """SELECT t.id, t.start_location, t.destination, t.travel_date,
                    t.seat_count, t.description, t.user_id, u.username,
                    t.seat_count - (
                        SELECT COUNT(*)
                        FROM participants p
                        WHERE p.trip_id = t.id
                    ) AS seats_left
             FROM trips t, users u
             WHERE t.user_id = u.id
             ORDER BY t.id DESC
             LIMIT ? OFFSET ?"""

    offset = (page - 1) * page_size

    return db.query(sql, [page_size, offset])

def count_trips():
    """Return the total number of trips"""
    sql = "SELECT COUNT(*) AS total FROM trips"
    return db.query(sql)[0]["total"]

def add_trip(start_location, destination, travel_date, seat_count,
             description, user_id, classification_ids):
    """Create a trip and save its classifications"""
    con = db.get_connection()
    try:
        with con:
            sql = """INSERT INTO trips
                     (start_location, destination, travel_date, seat_count,
                      description, user_id)
                     VALUES (?, ?, ?, ?, ?, ?)"""

            result = con.execute(sql, [start_location, destination, travel_date,
                                       seat_count, description, user_id])

            trip_id = result.lastrowid

            sql = """INSERT INTO trip_classifications
                     (trip_id, classification_id)
                     VALUES (?, ?)"""

            for classification_id in classification_ids:
                con.execute(sql, [trip_id, classification_id])

        return trip_id
    finally:
        con.close()

def get_trip(trip_id):
    """Return a trip by its ID"""
    sql = """SELECT t.id, t.start_location, t.destination, t.travel_date,
                    t.seat_count, t.description, t.user_id, u.username
             FROM trips t, users u
             WHERE t.user_id = u.id AND t.id = ?"""
    result = db.query(sql, [trip_id])
    return result[0] if result else None

def update_trip(trip_id, start_location, destination, travel_date,
                seat_count, description, classification_ids):
    """Update an existing trip"""
    con = db.get_connection()
    try:
        with con:
            sql = """UPDATE trips
                     SET start_location = ?, destination = ?, travel_date = ?,
                         seat_count = ?, description = ?
                     WHERE id = ?"""

            con.execute(sql, [start_location, destination, travel_date,
                              seat_count, description, trip_id])

            sql = "DELETE FROM trip_classifications WHERE trip_id = ?"
            con.execute(sql, [trip_id])

            sql = """INSERT INTO trip_classifications
                     (trip_id, classification_id)
                     VALUES (?, ?)"""

            for classification_id in classification_ids:
                con.execute(sql, [trip_id, classification_id])
    finally:
        con.close()

def remove_trip(trip_id):
    """Delete a trip"""
    sql = "DELETE FROM trips WHERE id = ?"
    db.execute(sql, [trip_id])

def search_trips(start_location, destination, travel_date, page, page_size):
    """Search trips using filters and pagination"""
    sql = """SELECT t.id, t.start_location, t.destination, t.travel_date,
                    t.seat_count, t.description, t.user_id, u.username,
                    t.seat_count - (
                        SELECT COUNT(*)
                        FROM participants p
                        WHERE p.trip_id = t.id
                    ) AS seats_left
             FROM trips t, users u
             WHERE t.user_id = u.id
               AND instr(casefold_text(t.start_location), ?) > 0
               AND instr(casefold_text(t.destination), ?) > 0
               AND t.travel_date LIKE ?
             ORDER BY t.id DESC
             LIMIT ? OFFSET ?"""

    offset = (page - 1) * page_size

    return db.query(sql, [
        start_location.casefold(),
        destination.casefold(),
        "%" + travel_date + "%",
        page_size,
        offset
    ])

def count_search_trips(start_location, destination, travel_date):
    """Count trips matching the search filters"""
    sql = """SELECT COUNT(*) AS total
             FROM trips t
             WHERE instr(casefold_text(t.start_location), ?) > 0
               AND instr(casefold_text(t.destination), ?) > 0
               AND t.travel_date LIKE ?"""

    result = db.query(sql, [
        start_location.casefold(),
        destination.casefold(),
        "%" + travel_date + "%"
    ])

    return result[0]["total"]

def get_classifications():
    """Return available trip classifications"""
    sql = """SELECT id, category, name
             FROM classifications
             ORDER BY category, id"""
    return db.query(sql)

def get_trip_classifications(trip_id):
    """Return classifications selected for a trip"""
    sql = """SELECT c.id, c.category, c.name
             FROM classifications c, trip_classifications tc
             WHERE c.id = tc.classification_id
               AND tc.trip_id = ?
             ORDER BY c.category, c.id"""
    return db.query(sql, [trip_id])

def get_participants(trip_id):
    """Return users participating in a trip"""
    sql = """SELECT u.id, u.username
             FROM participants p, users u
             WHERE p.user_id = u.id AND p.trip_id = ?
             ORDER BY p.id"""
    return db.query(sql, [trip_id])

def add_participant(trip_id, user_id):
    """Attempt to add a user to a trip"""
    sql = """SELECT user_id, travel_date
             FROM trips
             WHERE id = ?"""
    result = db.query(sql, [trip_id])

    if not result:
        return "not_found"

    trip = result[0]

    if trip["user_id"] == user_id:
        return "own_trip"

    today = date.today().isoformat()

    if trip["travel_date"] < today:
        return "past"

    sql = """SELECT id FROM participants
             WHERE trip_id = ? AND user_id = ?"""
    if db.query(sql, [trip_id, user_id]):
        return "already_joined"

    sql = """INSERT INTO participants (trip_id, user_id)
             SELECT t.id, ?
             FROM trips t
             WHERE t.id = ?
               AND t.user_id != ?
               AND t.travel_date >= ?
               AND (SELECT COUNT(*)
                    FROM participants p
                    WHERE p.trip_id = t.id) < t.seat_count
               AND NOT EXISTS (
                   SELECT 1 FROM participants p
                   WHERE p.trip_id = t.id AND p.user_id = ?
               )"""

    try:
        rows = db.execute(sql, [
            user_id, trip_id, user_id, today, user_id
        ])
    except sqlite3.IntegrityError:
        return "already_joined"

    if rows == 1:
        return "joined"

    return "full"

def remove_participant(trip_id, user_id):
    """Remove a user from a trip"""
    sql = """DELETE FROM participants
             WHERE trip_id = ? AND user_id = ?"""
    return db.execute(sql, [trip_id, user_id]) == 1
