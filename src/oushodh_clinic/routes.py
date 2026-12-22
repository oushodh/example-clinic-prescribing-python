import logging

from oushodh import OushodhError

log = logging.getLogger("clinic")

# What a search row needs for the doctor to tell brands, strengths and forms apart. Answered, not stored.
ROW_FIELDS = ("id", "uuid", "product_name", "generic_name", "strength", "dosage_form", "manufacturer")


def search(client, q):
    if len(q.strip()) < 2:
        return 400, {"error": "q needs at least 2 characters"}
    try:
        answer = client.search(q.strip(), limit=10)
    except OushodhError as error:
        log.warning("search failed (status %s, code %s)", error.status, error.code)
        return 502, {"error": "search is not available now"}
    return 200, {"items": [{**{k: m.get(k) for k in ROW_FIELDS}, "manufacturer": (m.get("manufacturer") or {}).get("name")} for m in answer["items"]]}


def text(value, limit):
    return isinstance(value, str) and len(value) <= limit


def create_prescription(db, body):
    patient, lines = (body.get("patient_ref"), body.get("lines")) if isinstance(body, dict) else (None, None)
    if not text(patient, 200) or not patient.strip():
        return 400, {"error": "patient_ref is needed"}
    if not isinstance(lines, list) or not lines:
        return 400, {"error": "add at least one line"}
    for l in lines:
        ok = isinstance(l, dict) and text(l.get("uuid"), 64) and l["uuid"] and text(l.get("product_name"), 300) and l["product_name"]
        if not ok or not text(l.get("dose"), 500) or not text(l.get("directions"), 1000):
            return 400, {"error": "each line needs uuid, product_name, dose and directions"}

    with db:
        pid = db.execute("INSERT INTO prescriptions (patient_ref) VALUES (?)", (patient.strip(),)).lastrowid
        db.executemany(
            "INSERT INTO prescription_lines VALUES (?, ?, ?, ?, ?, ?)",
            [(pid, i, l["uuid"], l["product_name"], l["dose"].strip(), l["directions"].strip()) for i, l in enumerate(lines)],
        )
    return 201, {"id": pid}


def get_prescription(db, pid):
    row = db.execute("SELECT * FROM prescriptions WHERE id = ?", (pid,)).fetchone() if pid.isdigit() else None
    if row is None:
        return 404, {"error": "no such prescription"}
    lines = db.execute(
        "SELECT oushodh_uuid AS uuid, product_name, dose, directions FROM prescription_lines WHERE prescription_id = ? ORDER BY position",
        (row["id"],),
    ).fetchall()
    return 200, {"id": row["id"], "patient_ref": row["patient_ref"], "created_at": row["created_at"], "lines": [dict(l) for l in lines]}
