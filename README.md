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
git clone https://github.com/ar-gv-mv/csb-project.git
cd csb-project
```
### macOS and Linux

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

### Windows (PowerShell)

Create and activate a virtual environment:
```bash
py -m venv venv
.\venv\Scripts\Activate.ps1
```
Install Flask:
`python -m pip install flask`

Create the database:
`python -c "import sqlite3; con = sqlite3.connect('database.db'); con.executescript(open('schema.sql', encoding='utf-8').read()); con.close()"`

Set the Flask secret key:
`$env:TRIPMATE_SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")`

Start the application:
`flask run`

Open the application in your browser:

`http://127.0.0.1:5000`


## Pylint report

The report is available [Here](pylint-report.md).
