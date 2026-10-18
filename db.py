import sqlite3
from flask import g

def casefold_text(value):
    if value is None:
        return None
    return value.casefold()

def get_connection():
    con = sqlite3.connect("database.db")
    con.execute("PRAGMA foreign_keys = ON")
    con.row_factory = sqlite3.Row
    con.create_function("casefold_text", 1, casefold_text)
    return con

def execute(sql, params=[]):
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
    return g.last_insert_id

def query(sql, params=[]):
    con = get_connection()
    result = con.execute(sql, params).fetchall()
    con.close()
    return result