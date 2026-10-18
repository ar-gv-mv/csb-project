CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);

CREATE TABLE trips (
    id INTEGER PRIMARY KEY,
    start_location TEXT NOT NULL,
    destination TEXT NOT NULL,
    travel_date TEXT NOT NULL,
    seat_count INTEGER NOT NULL CHECK (seat_count BETWEEN 1 AND 8),
    description TEXT NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users
);

CREATE INDEX idx_trips_user_id_id
ON trips(user_id, id DESC);

CREATE TABLE classifications (
    id INTEGER PRIMARY KEY,
    category TEXT NOT NULL,
    name TEXT NOT NULL,
    UNIQUE(category, name)
);

CREATE TABLE trip_classifications (
    trip_id INTEGER NOT NULL REFERENCES trips ON DELETE CASCADE,
    classification_id INTEGER NOT NULL REFERENCES classifications,
    PRIMARY KEY (trip_id, classification_id)
);

CREATE TABLE participants (
    id INTEGER PRIMARY KEY,
    trip_id INTEGER NOT NULL REFERENCES trips ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users,
    UNIQUE(trip_id, user_id)
);

INSERT INTO classifications (category, name) VALUES
    ('style', 'Quiet'),
    ('style', 'Social'),
    ('preference', 'Pets allowed'),
    ('preference', 'Large luggage allowed'),
    ('preference', 'Music allowed');
