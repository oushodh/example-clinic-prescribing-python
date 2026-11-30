"""A prescription is the clinic's own record: the uuid, the name as shown that day, and the doctor's words."""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS prescriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_ref TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE TABLE IF NOT EXISTS prescription_lines (
    prescription_id INTEGER NOT NULL REFERENCES prescriptions(id),
    position INTEGER NOT NULL,
    oushodh_uuid TEXT NOT NULL,
    product_name TEXT NOT NULL,
    dose TEXT NOT NULL,
    directions TEXT NOT NULL
);
"""


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db
