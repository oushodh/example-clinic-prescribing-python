"""The routes. client is None when there is no key."""

import json
import re
from urllib.parse import parse_qs, unquote, urlsplit

from oushodh import OushodhError

from . import pages
from .db import add_prescription, find_prescription, list_prescriptions, save_uuid
from .web import log, same_site, send_html, send_json, static_file

# ValueError: an answer that is not JSON, or a key with letters that a header cannot hold.
API_ERRORS = (OushodhError, ValueError)
UUID = r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
MAX_LINES = 30
LOOKUP_SIZE = 10  # the most that one lookup takes


def refuse(status, error):
    return send_json(status, {"error": error})


def search(client, q):
    if not 3 <= len(q) <= 100:
        return refuse(400, "Type 3 to 100 letters.")
    if client is None:
        return refuse(503, "Search needs an API key. Set OUSHODH_API_KEY in .env, then start again.")
    try:
        answer = client.search(q, limit=10)
    except API_ERRORS as error:
        log.warning("search failed: %s", error)
        return refuse(502, "Search is not available right now. Try again in a minute.")
    fields = ("uuid", "product_name", "generic_name", "strength", "dosage_form")
    items = [
        {**{k: m[k] for k in fields}, "manufacturer": (m["manufacturer"] or {}).get("name")} for m in answer["items"]
    ]
    return send_json(200, {"items": items})


def text(value, limit):
    """The text without outer spaces, or None when it is missing, empty or too long."""
    return value.strip() or None if isinstance(value, str) and len(value) <= limit else None


def save(db, body):
    b = body if isinstance(body, dict) else {}
    patient_ref, sent = text(b.get("patient_ref"), 80), b.get("lines")
    if not patient_ref:
        return refuse(400, "Write a patient reference.")
    if not isinstance(sent, list) or not sent:
        return refuse(400, "Add at least one medicine.")
    if len(sent) > MAX_LINES:
        return refuse(400, f"A prescription has at most {MAX_LINES} medicines.")

    lines = []
    for x in sent:
        x = x if isinstance(x, dict) else {}
        limits = {"uuid": 36, "product_name": 200, "dose": 200, "directions": 400}
        line = {name: text(x.get(name), limit) for name, limit in limits.items()}
        if not all(line.values()) or not re.fullmatch(UUID, line["uuid"]):
            return refuse(400, "Each medicine needs a dose and directions.")
        lines.append(line)
    return send_json(201, {"id": add_prescription(db, patient_ref, lines)})


def read_medicines(db, client, prescription):
    """Reads the medicines again each time, 10 a call. The keys are the saved uuids."""
    found = {}
    if client is None:
        return found
    refs = list(dict.fromkeys(line["uuid"] for line in prescription["lines"]))
    try:
        for start in range(0, len(refs), LOOKUP_SIZE):
            for item in client.lookup_medicines(refs[start : start + LOOKUP_SIZE])["items"]:
                ref, medicine = item["ref"], item["medicine"]
                if medicine is None:
                    continue
                found[ref] = medicine
                # Two records were merged: the old uuid still works, but the returned one is the one to keep.
                if medicine["uuid"] != ref:
                    save_uuid(db, prescription["id"], ref, medicine["uuid"])
    except API_ERRORS as error:
        log.warning("details for prescription %s unavailable: %s", prescription["id"], error)
    return found


def dispatch(db, client, method, target, headers, body=b""):
    url = urlsplit(target)
    path = unquote(url.path)

    def show(status, title, content=""):
        return send_html(status, pages.page(title, content, client is not None))

    if method == "POST":
        if path != "/prescriptions":
            return refuse(404, "Not found")
        if not same_site(headers):
            return refuse(403, "This request came from another site.")
        try:
            return save(db, json.loads(body))
        except ValueError:
            return refuse(400, "This request could not be read.")

    if path == "/":
        return show(200, "Write a prescription", pages.write_page(list_prescriptions(db)))
    if path == "/search":
        return search(client, parse_qs(url.query).get("q", [""])[0].strip())
    if file := static_file(path):
        return file

    # A browser gets a page; a program gets JSON.
    wants_page = "text/html" in (headers.get("Accept") or "")
    number = re.fullmatch(r"/prescriptions/([0-9]{1,15})", path)
    prescription = find_prescription(db, int(number[1])) if number else None
    if prescription is None:
        return show(404, "Page not found") if wants_page else refuse(404, "Not found")
    if not wants_page:
        return send_json(200, prescription)
    content = pages.read_page(prescription, read_medicines(db, client, prescription))
    return show(200, f"Prescription {prescription['id']}", content)
