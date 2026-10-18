"""Generate test data for large-database testing"""
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from werkzeug.security import generate_password_hash

USER_COUNT = 20
TRIP_COUNT = 10000

cities = ["Helsinki", "Tampere", "Turku", "Jyväskylä", "Oulu", "Espoo"]

if not Path("database.db").exists():
    raise SystemExit("Create database.db using schema.sql first.")

con = sqlite3.connect("database.db")
con.execute("PRAGMA foreign_keys = ON")

try:
    if con.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
        raise SystemExit("Use an empty test database.")

    style = con.execute("""SELECT id FROM classifications
                        WHERE category = 'style' LIMIT 1""").fetchone()

    if style is None:
        raise SystemExit("No travel styles found in the database.")

    password_hash = generate_password_hash("test12345")

    with con:
        user_ids = []

        for i in range(USER_COUNT):
            result = con.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                [f"testik{i + 1}", password_hash]
            )
            user_ids.append(result.lastrowid)

        for i in range(TRIP_COUNT):
            start_location = cities[i % len(cities)]
            destination = cities[(i + 1) % len(cities)]

            travel_date = (
                date.today() + timedelta(days=i % 300 + 1)
            ).isoformat()

            result = con.execute(
                """INSERT INTO trips
                   (start_location, destination, travel_date,
                    seat_count, description, user_id)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                [
                    start_location, destination, travel_date,
                    3, "Generated test trip", user_ids[i % USER_COUNT]
                ]
            )

            con.execute(
                """INSERT INTO trip_classifications
                   (trip_id, classification_id)
                   VALUES (?, ?)""",
                [result.lastrowid, style[0]]
            )

    print(f"Created {USER_COUNT} users and {TRIP_COUNT} trips.")

finally:
    con.close()
