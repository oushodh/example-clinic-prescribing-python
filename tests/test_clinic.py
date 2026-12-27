import json
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import httpx
import pytest
from oushodh import APITimeoutError, OushodhError

from oushodh_clinic.client import make_client
from oushodh_clinic.db import create, find_prescription
from oushodh_clinic.pages import date_text
from oushodh_clinic.routes import dispatch
from oushodh_clinic.web import FILES, serve, static_file

NAPA = "01a1ba6f-f4d6-7143-ac84-9376f520eef8"
ACE = "01a1ba6f-f258-7524-8967-572db5b736fc"
MEDICINE = {
    "uuid": NAPA,
    "product_name": "Napa 500 mg Tablet",
    "generic_name": "Para<b>cetamol</b>",
    "strength": "500 mg",
    "dosage_form": None,
    "manufacturer": {"id": 1, "name": "Beximco"},
    "price": 1.2,
}
LINE = {"uuid": NAPA, "product_name": "Napa 500 mg Tablet", "dose": "as <i>written</i>", "directions": "as written"}


class FakeClient:
    def __init__(self, fail=False, uuid=NAPA):
        self.fail, self.uuid, self.calls = fail, uuid, []

    def answer(self, value, *call):
        self.calls.append(call)
        if self.fail:
            raise APITimeoutError("slow")
        return value

    def search(self, q, *, limit):
        return self.answer({"items": [MEDICINE], "total": 1}, "search", q, limit)

    def lookup_medicines(self, refs):
        known = {**MEDICINE, "uuid": self.uuid}
        items = [{"ref": ref, "medicine": known if ref == NAPA else None} for ref in refs]
        return self.answer({"items": items}, "lookup", len(refs))


@pytest.fixture
def db(tmp_path):
    return create(str(tmp_path / "clinic.db"))


def get(db, client, path, accept="text/html"):
    status, _, body = dispatch(db, client, "GET", path, {"Accept": accept})
    return status, body.decode()


def post(db, value, origin="http://clinic.test"):
    headers = {"Origin": origin, "Host": "clinic.test"}
    status, _, body = dispatch(db, None, "POST", "/prescriptions", headers, json.dumps(value).encode())
    return status, json.loads(body)


def test_search_asks_for_10_rows_without_a_price_and_refuses_short_text(db):
    client = FakeClient()
    status, body = get(db, client, "/search?q=nap")
    item = json.loads(body)["items"][0]
    assert status == 200 and client.calls == [("search", "nap", 10)]
    assert item["manufacturer"] == "Beximco" and item["strength"] == "500 mg" and "price" not in item
    assert get(db, client, "/search?q=na")[0] == 400 and len(client.calls) == 1
    assert get(db, FakeClient(fail=True), "/search?q=nap")[0] == 502


def test_a_prescription_keeps_the_words_and_is_json_for_a_program(db):
    status, saved = post(db, {"patient_ref": "case 12", "lines": [LINE]})
    assert status == 201
    client = FakeClient()
    status, body = get(db, client, f"/prescriptions/{saved['id']}", accept="*/*")
    got = json.loads(body)
    assert status == 200 and got["patient_ref"] == "case 12" and got["lines"] == [LINE] and client.calls == []


def test_the_page_reads_details_live_escapes_them_and_leaves_null_out(db):
    number = post(db, {"patient_ref": "case <13>", "lines": [LINE]})[1]["id"]
    client = FakeClient()
    _, html = get(db, client, f"/prescriptions/{number}")
    assert client.calls == [("lookup", 1)]
    assert "Para&lt;b&gt;cetamol&lt;/b&gt;" in html and "as &lt;i&gt;written&lt;/i&gt;" in html
    assert "case &lt;13&gt;" in html and "<dt>Manufacturer</dt><dd>Beximco</dd>" in html
    assert not any(x in html for x in ("Dosage form", "None", "not available right now"))


def test_with_the_api_down_the_page_still_shows_the_prescription(db):
    status, html = get(db, FakeClient(fail=True), "/prescriptions/1")
    assert status == 200 and "Napa 500 mg Tablet" in html
    assert "Medicine details are not available right now." in html


def test_more_than_10_medicines_are_read_10_a_call(db):
    lines = [{**LINE, "uuid": f"{i:08}-0000-0000-0000-000000000000"} for i in range(12)]
    number = post(db, {"patient_ref": "case 14", "lines": lines})[1]["id"]
    client = FakeClient()
    get(db, client, f"/prescriptions/{number}")
    assert client.calls == [("lookup", 10), ("lookup", 2)]


def test_merged_medicine_saves_the_returned_uuid_and_keeps_the_words(db):
    _, html = get(db, FakeClient(uuid=ACE), "/prescriptions/1")
    saved = find_prescription(db, 1)["lines"][0]
    assert (saved["uuid"], saved["product_name"]) == (ACE, "Napa 500 mg Tablet") and "Beximco" in html


@pytest.mark.parametrize(
    "body",
    [
        None,
        {"lines": [LINE]},
        {"patient_ref": " ", "lines": [LINE]},
        {"patient_ref": "x", "lines": []},
        {"patient_ref": "x", "lines": [None]},
        {"patient_ref": "x", "lines": [{**LINE, "dose": ""}]},
        {"patient_ref": "x", "lines": [{**LINE, "dose": 1}]},
        {"patient_ref": "x", "lines": [{**LINE, "uuid": "u-1"}]},
        {"patient_ref": "x", "lines": [LINE] * 31},
    ],
)
def test_bad_prescriptions_are_refused(db, body):
    assert post(db, body)[0] == 400


def test_another_site_and_a_broken_body_are_refused(db):
    assert post(db, {"patient_ref": "x", "lines": [LINE]}, "https://elsewhere.test")[0] == 403
    assert dispatch(db, None, "POST", "/prescriptions", {}, b"{")[0] == 400


def test_unknown_prescription_is_404(db):
    for path in ("/prescriptions/99", "/prescriptions/x", "/prescriptions/", "/nope"):
        assert get(db, None, path)[0] == 404 and get(db, None, path, accept="*/*")[0] == 404


def test_without_a_key_the_pages_say_what_to_do(db):
    for path in ("/", "/prescriptions/1"):
        status, html = get(db, None, path)
        assert status == 200
        assert "Set <code>OUSHODH_API_KEY</code> in <code>.env</code>, then start again" in html
    assert get(db, None, "/search?q=napa")[0] == 503


def test_dates_are_in_dhaka_time():
    assert date_text("2026-12-27T18:05:00Z") == "28 Dec, 2026, 00:05"


def test_the_browser_files_use_this_server_only_and_no_value_becomes_html():
    for file in FILES:
        text = static_file(file)[2].decode()
        assert not any(bad in text for bad in ("innerHTML", "insertAdjacentHTML", "api.oushodh.dev"))


def test_without_a_key_there_is_no_client(monkeypatch):
    monkeypatch.setenv("OUSHODH_API_KEY", "")
    assert make_client() is None


@pytest.mark.parametrize(("status", "code"), [(500, "internal"), (429, "rate_limited"), (429, "quota_exceeded")])
def test_a_page_never_waits_for_a_retry_and_the_log_has_no_key(monkeypatch, caplog, status, code):
    monkeypatch.setenv("OUSHODH_API_KEY", "test-key")
    calls = []

    def api(request):
        calls.append(request)
        headers = {"Retry-After": "40", "X-Request-Id": "req-1"}
        return httpx.Response(status, json={"error": {"code": code, "message": "no"}}, headers=headers)

    with pytest.raises(OushodhError):
        make_client(httpx.MockTransport(api)).get_medicine(NAPA)
    assert len(calls) == 1
    assert f"{status} {code} request req-1" in caplog.text and "test-key" not in caplog.text


def test_server_sends_the_files_limits_the_body_and_hides_a_crash():
    def app(method, target, headers, body):
        if target == "/crash":
            raise RuntimeError("secret")
        return dispatch(None, None, method, target, headers, body)

    server = serve("127.0.0.1", 0, app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        for file in FILES:
            with urlopen(base + file) as res:
                assert res.status == 200 and res.headers["X-Content-Type-Options"] == "nosniff"
        with pytest.raises(HTTPError) as error:
            urlopen(base + "/crash")
        assert error.value.code == 500 and b"secret" not in error.value.read()
        with pytest.raises(HTTPError) as error:
            urlopen(Request(base + "/prescriptions", headers={"Content-Length": "70000"}, method="POST"))
        assert error.value.code == 413
    finally:
        server.shutdown()
        server.server_close()
