"""A prescription is the clinic's own record: the uuid, the name as shown that day, and the prescriber's words."""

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


# So the first page is not empty. The dose has no amount: this app never suggests one.
WORDS = {"dose": "In the prescriber's words", "directions": "In the prescriber's words"}
SEED = [
    {"uuid": "01a1ba6f-f4d6-7143-ac84-9376f520eef8", "product_name": "Napa 500 mg Tablet", **WORDS},
    {"uuid": "01a1ba6f-f71d-74e9-9b5d-7078fe508a55", "product_name": "Seclo 20 mg Capsule", **WORDS},
]


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    return db


def create(path):
    """Makes the tables and the first prescription. Safe to run at every start."""
    db = connect(path)
    db.executescript(SCHEMA)
    if not list_prescriptions(db):
        add_prescription(db, "case 1", SEED)
    return db


def list_prescriptions(db):
    return db.execute("SELECT * FROM prescriptions ORDER BY id DESC LIMIT 20").fetchall()


def find_prescription(db, number):
    row = db.execute("SELECT * FROM prescriptions WHERE id = ?", (number,)).fetchone()
    if row is None:
        return None
    lines = db.execute(
        "SELECT oushodh_uuid AS uuid, product_name, dose, directions FROM prescription_lines"
        " WHERE prescription_id = ? ORDER BY position",
        (number,),
    )
    return {**dict(row), "lines": [dict(line) for line in lines]}


def add_prescription(db, patient_ref, lines):
    with db:
        number = db.execute("INSERT INTO prescriptions (patient_ref) VALUES (?)", (patient_ref,)).lastrowid
        db.executemany(
            "INSERT INTO prescription_lines VALUES (?, ?, ?, ?, ?, ?)",
            [(number, i, x["uuid"], x["product_name"], x["dose"], x["directions"]) for i, x in enumerate(lines)],
        )
    return number


def save_uuid(db, number, old, new):
    with db:
        db.execute(
            "UPDATE prescription_lines SET oushodh_uuid = ? WHERE prescription_id = ? AND oushodh_uuid = ?",
            (new, number, old),
        )
