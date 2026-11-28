import pytest
from fastapi.testclient import TestClient

from helpers import settings
from server import admin, auth
from server.api import create_app

FAMILY = {"deceased_name": "ರಾಮಪ್ಪ", "deceased_sex": "M", "spouse": "ಲಕ್ಷ್ಮಮ್ಮ",
          "children": [{"name": "ರವಿ", "sex": "M", "alive": True}, {"name": "ಕಾವ್ಯ", "sex": "F", "alive": True}]}


@pytest.fixture
def app(tmp_path):
    a = create_app(settings(tmp_path))
    e = a.state.engine
    admin.seed_demo(e)
    auth.add_user(e, name="other", phone="other", role="officer", password="pw", villages=["V2"])
    auth.add_user(e, name="sup", phone="sup", role="supervisor", password="pw")
    auth.add_user(e, name="adm", phone="adm", role="admin", password="pw")
    return a


def client(app, phone="demo", pw=None):
    c = TestClient(app, raise_server_exceptions=False)
    if phone:
        assert c.post("/api/login", json={"phone": phone, "password": pw or ("demo" if phone == "demo" else "pw")}).status_code == 200
    return c


def new_case(c):
    item = c.get("/api/worklist").json()["items"][0]["id"]
    cid = c.post("/api/cases", json={"worklist_item_id": item}).json()["id"]
    assert c.post(f"/api/cases/{cid}/consent", json={"given": True}).status_code == 200
    return cid


def test_login_sets_cookie_and_me(app):
    c = client(app)
    assert "pm_session" in c.cookies
    assert c.get("/api/me").json()["role"] == "officer"


def test_bad_password_401(app):
    c = TestClient(app)
    assert c.post("/api/login", json={"phone": "demo", "password": "no"}).status_code == 401


def test_login_limited_after_5_fails(app):
    c = TestClient(app)
    for _ in range(5):
        c.post("/api/login", json={"phone": "demo", "password": "no"})
    assert c.post("/api/login", json={"phone": "demo", "password": "demo"}).status_code == 429


def test_unauthenticated_401(app):
    assert TestClient(app).get("/api/worklist").status_code == 401


def test_full_case_flow_to_pdf(app):
    c = client(app)
    cid = new_case(c)
    for action, body in (("family", FAMILY), ("land", {"village": "ದೊಡ್ಡಮಸ್ಕಲ್", "survey": "16"}), ("blockers", {}),
                         ("heirs", {}), ("readback", {}), ("confirm", {}), ("papers", {})):
        r = c.post(f"/api/cases/{cid}/{action}", json=body)
        assert r.status_code == 200, (action, r.text)
    r = c.get(f"/api/cases/{cid}/pack")
    assert r.status_code == 200 and r.content[:4] == b"%PDF" and r.headers["content-type"] == "application/pdf"
    assert c.post(f"/api/cases/{cid}/visit-done").status_code == 200
    assert c.get(f"/api/cases/{cid}").json()["stage"] == "visit_done"
    actions = [a["action"] for a in c.get(f"/api/cases/{cid}/audit").json()]
    assert actions[:3] == ["create", "consent", "record_family"]


def test_other_village_case_is_404(app):
    cid = new_case(client(app))
    other = client(app, "other")
    assert other.get(f"/api/cases/{cid}").status_code == 404
    assert other.post(f"/api/cases/{cid}/forget").status_code == 404
    assert other.get("/api/worklist").json()["items"] == []


def test_supervisor_cannot_post_403(app):
    cid = new_case(client(app))
    s = client(app, "sup")
    assert s.get(f"/api/cases/{cid}").status_code == 200
    assert s.post(f"/api/cases/{cid}/forget").status_code == 403


def test_duplicate_names_422(app):
    c = client(app)
    cid = new_case(c)
    kids = [{"name": "ರವಿ", "sex": "M", "alive": True}] * 2
    r = c.post(f"/api/cases/{cid}/family", json={**FAMILY, "children": kids})
    assert r.status_code == 422 and "names must be unique" in r.json()["error"]


def test_bad_family_body_422(app):
    c = client(app)
    cid = new_case(c)
    assert c.post(f"/api/cases/{cid}/family", json={"deceased_sex": "M"}).status_code == 422
    assert c.post(f"/api/cases/{cid}/family", json={**FAMILY, "evil": 1}).status_code == 422


def test_family_save_idempotent(app):
    c = client(app)
    cid = new_case(c)
    for _ in range(2):
        assert c.post(f"/api/cases/{cid}/family", json={**FAMILY, "draft_id": "abc"}).status_code == 200
    assert len(c.get(f"/api/cases/{cid}").json()["children"]) == 2
    assert [a["action"] for a in c.get(f"/api/cases/{cid}/audit").json()].count("record_family") == 2


def test_import_worklist_excel_bom(app):
    data = b"\xef\xbb\xbfvillage_code,survey,hissa,owner_name\nDEMO,16,1,\xe0\xb2\xb0\xe0\xb2\xbe\xe0\xb2\xae\xe0\xb2\xaa\xe0\xb3\x8d\xe0\xb2\xaa\n"
    a = client(app, "adm")
    r = a.post("/api/worklist/import", files={"file": ("w.csv", data, "text/csv")})
    assert r.status_code == 200 and r.json()["imported"] == 1
    items = a.get("/api/worklist?village=DEMO").json()["items"]
    assert items[-1]["owner_name"] == "ರಾಮಪ್ಪ"
    assert client(app).post("/api/worklist/import", files={"file": ("w.csv", data, "text/csv")}).status_code == 403


def test_dashboard_counts_by_stage(app):
    new_case(client(app))
    d = client(app, "sup").get("/api/dashboard").json()
    assert d["by_village_stage"]["DEMO"]["consented"] == 1
    assert client(app).get("/api/dashboard").status_code == 403


def test_gate_error_409(app):
    c = client(app)
    cid = new_case(c)
    c.post(f"/api/cases/{cid}/family", json=FAMILY)
    r = c.post(f"/api/cases/{cid}/papers")
    assert r.status_code == 409 and r.json()["error"] == "confirm first"


def test_rate_limit_429(app):
    c = client(app)
    codes = [c.get("/api/me").status_code for _ in range(121)]
    assert codes[-1] == 429 and codes[0] == 200


def test_crash_is_500_without_trace(app):
    c = client(app)
    cid = new_case(c)
    app.state.service.adapters.survey_index.locate = lambda *a: 1 / 0
    r = c.post(f"/api/cases/{cid}/land", json={"village": "x", "survey": "1"})
    assert r.status_code == 500 and "Traceback" not in r.text and "ZeroDivision" not in r.text


def test_healthz(app):
    assert TestClient(app).get("/healthz").json() == {"ok": True}
