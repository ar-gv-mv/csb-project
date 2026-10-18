"""Database connection and query helpers for TripMate"""
import sqlite3
from flask import g

def casefold_text(value):
    """Convert text to a case insensitive form for Unicode search"""
    if value is None:
        return None
    return value.casefold()

def get_connection():
    """Open a SQLite connection with application settings"""
    con = sqlite3.connect("database.db")
    con.execute("PRAGMA foreign_keys = ON")
    con.row_factory = sqlite3.Row
    con.create_function("casefold_text", 1, casefold_text)
    return con

def execute(sql, params=None):
    """Execute a database statement"""
    if params is None:
        params = []
    con = get_connection()
    try:
        result = con.execute(sql, params)
        con.commit()
        g.last_insert_id = result.lastrowid
        return result.rowcount
    except sqlite3.Error:
        con.rollback()
        raise
    finally:
        con.close()

def last_insert_id():
    """Return the ID of the most recently inserted row"""
    return g.last_insert_id

def query(sql, params=None):
    """Execute a query and return its rows"""
    if params is None:
        params = []
    con = get_connection()
    result = con.execute(sql, params).fetchall()
    con.close()
    return result
