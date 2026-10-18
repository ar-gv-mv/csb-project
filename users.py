"""Database operations for TripMate users"""
import db

def get_user(user_id):
    """Return a user by ID"""
    sql = "SELECT id, username FROM users WHERE id = ?"
    result = db.query(sql, [user_id])
    if result:
        return result[0]
    return None

def get_user_trips(user_id, page, page_size):
    """Return a paginated list of a user's trips"""
    sql = """SELECT id, start_location, destination, travel_date
             FROM trips
             WHERE user_id = ?
             ORDER BY id DESC
             LIMIT ? OFFSET ?"""

    offset = (page - 1) * page_size

    return db.query(sql, [user_id, page_size, offset])

def count_user_trips(user_id):
    """Count trips created by a user."""
    sql = """SELECT COUNT(*) AS total
             FROM trips
             WHERE user_id = ?"""

    return db.query(sql, [user_id])[0]["total"]

def get_user_by_username(username):
    """Find a user by username"""
    sql = "SELECT id, password_hash FROM users WHERE username = ?"
    result = db.query(sql, [username])

    if result:
        return result[0]

    return None
