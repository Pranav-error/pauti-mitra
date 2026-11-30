"""Deferred minors from the final review: M1, M2, M5, M6, M7, view audit."""
import hashlib
import hmac
import json

from fastapi.testclient import TestClient

from helpers import settings
from server import admin
from server.api import create_app
from test_api import FAMILY, client, new_case, app  # noqa: F401  (app is a fixture)
from test_cases import ME, started, svc  # noqa: F401


def test_m1_malformed_family_is_422_not_500(app):
    c = client(app)
    cid = new_case(c)
    for bad in ({**FAMILY, "children": ["x"]}, {**FAMILY, "deceased_name": 5}, {**FAMILY, "deceased_sex": "Q"},
                {**FAMILY, "children": [{"sex": "M"}]}, {**FAMILY, "spouse": ["a"]}):
        r = c.post(f"/api/cases/{cid}/family", json=bad)
        assert r.status_code == 422, (bad, r.status_code, r.text)


def test_m1_malformed_land_is_422(app):
    c = client(app)
    cid = new_case(c)
    c.post(f"/api/cases/{cid}/family", json=FAMILY)
    assert c.post(f"/api/cases/{cid}/land", json={"village": ["x"], "survey": "1"}).status_code == 422


def test_m2_spouse_name_stripped_for_uniqueness(svc):
    cid = svc.create(ME)["id"]
    svc.consent(ME, cid, True)
    r = svc.record_family(ME, cid, draft_id=None, deceased_name="ರಾಮಪ್ಪ", deceased_sex="M", spouse="ಲಕ್ಷ್ಮಮ್ಮ ",
                          children=[{"name": "ಲಕ್ಷ್ಮಮ್ಮ", "sex": "F", "alive": True}])
    assert r == {"error": "names must be unique: ಲಕ್ಷ್ಮಮ್ಮ"}


def test_m5_wrong_survey_keeps_found_land(svc):
    cid = started(svc)
    svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "16")
    svc.adapters.land.hissas = ["1", "2"]
    svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "99")          # asks for a hissa: nothing replaced yet
    assert svc.case_view(cid)["land"]["survey"] == "16"


def test_m6_whatsapp_duplicate_delivery_queued_once(tmp_path):
    app = create_app(settings(tmp_path, WA_TOKEN="t", WA_PHONE_ID="p", WA_APP_SECRET="s", WA_VERIFY="v"))
    c = TestClient(app)
    hook = {"entry": [{"changes": [{"value": {"messages": [{"id": "wamid.1", "from": "91990", "type": "text", "text": {"body": "hi"}}]}}]}]}
    body = json.dumps(hook).encode()
    sig = "sha256=" + hmac.new(b"s", body, hashlib.sha256).hexdigest()
    for _ in range(2):
        assert c.post("/webhook", content=body, headers={"X-Hub-Signature-256": sig}).status_code == 200
    assert app.state.wa_jobs.qsize() == 1


def test_m7_times_are_marked_utc_and_views_audited(app):
    c = client(app)
    cid = new_case(c)
    c.get(f"/api/cases/{cid}")
    a = c.get(f"/api/cases/{cid}/audit").json()
    assert all(e["at"].endswith("Z") for e in a)
    assert "view" in [e["action"] for e in a]
