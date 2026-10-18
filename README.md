# TripMate

## Features

The application helps users find travel companions for trips, e.g. when someone needs to get from Helsinki to Tampere.

* Users can create an account, log in and log out.
* Users can create trip posts and edit or delete their own posts.
* A trip post contains the starting location, destination, date, seats and description.
* Users can browse trips created by other users and view trip details.
* Users can search for trips by starting location, destination and date.
* The user page shows the number of trips created by the user and lists their trips.
* Trips can be classified by travel style and ride preferences and the trip date has not passed.
* Users can join trips created by other users if seats are available.
* Users can leave trips they have joined.
* Each trip page shows the participants and the number of remaining seats.

## Installation

Clone the repository:

```bash
git clone https://github.com/ar-gv-mv/tripmate.git
cd tripmate
```

Create a virtual environment:

`python3 -m venv venv`

Activate the virtual environment:

`source venv/bin/activate`

Install Flask:

`pip install flask`

Create the database:

`sqlite3 database.db < schema.sql`

Set the Flask secret key:

`export TRIPMATE_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"`

Start the application:

`flask run`

Open the application in your browser:

`http://127.0.0.1:5000`

## Testing with a large dataset

The application was tested with 10 000 trips and 20 users using `seed.py`. The home page, trip search, user profiles and pagination worked correctly. The application ran smoothly without noticeable delays.

To generate 10 000 test trips and 20 users, create an empty database using schema.sql, then run:

`python seed.py`

The script stops if the database already contains users. In that case, to reset the database and generate new test data, run:

```bash
rm database.db
sqlite3 database.db < schema.sql
python seed.py
```

## Pylint report

The report is available [Here](pylint-report.md).
