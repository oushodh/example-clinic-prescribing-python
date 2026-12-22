import pytest
from oushodh import APITimeoutError

from oushodh_clinic.cli import dispatch
from oushodh_clinic.db import connect

ITEM = {"id": "MED-1", "uuid": "u-1", "product_name": "Napa 500 mg Tablet", "generic_name": "Paracetamol",
        "strength": "500 mg", "dosage_form": "Tablet", "manufacturer": {"id": 1, "name": "Beximco"}, "prices": {"unit": {"amount": 1}}}


class FakeClient:
    def __init__(self, fail=False):
        self.fail, self.calls = fail, []

    def search(self, q, *, limit=None):
        self.calls.append((q, limit))
        if self.fail:
            raise APITimeoutError("slow")
        return {"items": [ITEM], "total": 1}


@pytest.fixture
def db(tmp_path):
    return connect(str(tmp_path / "clinic.db"))


def test_page_has_debounce_and_minimum():
    status, html = dispatch(None, None, "GET", "/")
    assert status == 200 and "setTimeout(() => search(q), 250)" in html and "q.length < 2" in html


def test_search_limit_10_and_row_fields_only(db):
    client = FakeClient()
    status, body = dispatch(db, client, "GET", "/search?q=napa")
    assert status == 200 and client.calls == [("napa", 10)]
    assert body["items"][0]["manufacturer"] == "Beximco"
    assert body["items"][0]["strength"] == "500 mg" and "prices" not in body["items"][0]


def test_search_short_and_failing(db):
    assert dispatch(db, FakeClient(), "GET", "/search?q=n")[0] == 400
    assert dispatch(db, FakeClient(fail=True), "GET", "/search?q=napa")[0] == 502


def test_save_and_read_back(db):
    body = {"patient_ref": "demo-001", "lines": [{"uuid": "u-1", "product_name": "Napa 500 mg Tablet", "dose": "1 tablet", "directions": "after food, 3 times a day"}]}
    status, saved = dispatch(db, None, "POST", "/prescriptions", body)
    assert status == 201
    status, got = dispatch(db, None, "GET", f"/prescriptions/{saved['id']}")
    assert status == 200 and got["patient_ref"] == "demo-001"
    assert got["lines"] == [{"uuid": "u-1", "product_name": "Napa 500 mg Tablet", "dose": "1 tablet", "directions": "after food, 3 times a day"}]


@pytest.mark.parametrize("body", [None, {}, {"patient_ref": "", "lines": []}, {"patient_ref": "x", "lines": []},
                                  {"patient_ref": "x", "lines": [{"uuid": "u", "product_name": "n", "dose": 1, "directions": ""}]}])
def test_bad_prescriptions_are_rejected(db, body):
    assert dispatch(db, None, "POST", "/prescriptions", body)[0] == 400


def test_unknown_prescription_is_404(db):
    assert dispatch(db, None, "GET", "/prescriptions/99")[0] == 404
    assert dispatch(db, None, "GET", "/prescriptions/x")[0] == 404
