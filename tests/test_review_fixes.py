"""Regression tests for the final review's findings (C1, I1-I4, M4)."""
import sqlalchemy as sa
from fastapi.testclient import TestClient

from helpers import settings
from server import admin, db, jobs
from server.api import create_app
from test_cases import FAMILY, ME, count, started, svc  # noqa: F401  (svc is a fixture)
from test_jobs import tracked_case


def papers_ready(svc):
    cid = started(svc)
    svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "16")
    svc.read_back(ME, cid)
    svc.confirm(ME, cid)
    svc.make_papers(ME, cid)
    return cid


def test_c1_family_change_drops_old_pack(svc):
    cid = papers_ready(svc)
    with svc.engine.connect() as c:
        path = c.execute(sa.select(db.documents.c.path)).scalar()
    svc.record_family(ME, cid, draft_id=None, **{**FAMILY, "children": [{"name": "ರವಿ", "sex": "M", "alive": True}]})
    assert count(svc, db.documents, cid) == 0
    import os
    assert not os.path.exists(path)
    svc.read_back(ME, cid)
    svc.confirm(ME, cid)
    assert svc.case_view(cid)["stage"] == "confirmed"          # not papers_ready with the old heirs
    assert svc.mark_visit_done(ME, cid) == {"error": "papers first"}


def test_c1_land_change_drops_old_pack(svc):
    cid = papers_ready(svc)
    svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "17")
    assert count(svc, db.documents, cid) == 0


def test_c1_pack_resent_on_whatsapp_after_change(svc):
    cid = papers_ready(svc)
    with svc.engine.begin() as c:
        c.execute(db.conversations.insert().values(case_id=cid, sender_hash="h", messages=[], pack_sent=True))
    svc.record_family(ME, cid, draft_id=None, **FAMILY)
    with svc.engine.connect() as c:
        assert c.execute(sa.select(db.conversations.c.pack_sent)).scalar() is False


def test_i1_worklist_item_village_wins(tmp_path):
    app = create_app(settings(tmp_path))
    admin.seed_demo(app.state.engine)
    c = TestClient(app)
    c.post("/api/login", json={"phone": "demo", "password": "demo"})
    item = c.get("/api/worklist").json()["items"][0]["id"]
    cid = c.post("/api/cases", json={"worklist_item_id": item, "village_code": "ELSEWHERE"}).json()["id"]
    assert c.get(f"/api/cases/{cid}").json()["village_code"] == "DEMO"


def test_m4_double_tap_one_case(tmp_path):
    app = create_app(settings(tmp_path))
    admin.seed_demo(app.state.engine)
    svc = app.state.service
    a = svc.create("user:1", worklist_item_id=1)
    b = svc.create("user:1", worklist_item_id=1)
    assert a["id"] == b["id"] and count(svc, db.cases) == 1


def test_i2_untrackable_case_does_not_block_batch(svc):
    stuck = tracked_case(svc)
    with svc.engine.begin() as c:   # land never checked (portal was down)
        c.execute(db.land.update().where(db.land.c.case_id == stuck).values(checked_at=None))
    svc.adapters.land.down = True
    jobs.run_tracking(svc, svc.adapters, svc.settings, db.now())
    v = svc.case_view(stuck)
    assert v["tracking"][-1]["status"] == "unknown"
    with svc.engine.connect() as c:
        assert c.execute(sa.select(db.cases.c.last_tracked_at).where(db.cases.c.id == stuck)).scalar() is not None


def test_i2_unchecked_land_rechecked_by_tracking(svc):
    cid = tracked_case(svc)
    with svc.engine.begin() as c:
        c.execute(db.land.update().where(db.land.c.case_id == cid).values(checked_at=None))
    svc.adapters.land.owner_names = ["ರವಿ ಬಿನ್ ಲೇ ರಾಮಪ್ಪ"]
    jobs.run_tracking(svc, svc.adapters, svc.settings, db.now())
    v = svc.case_view(cid)
    assert v["land"]["checked"] is True and v["stage"] == "done"


def test_i3_case_ids_not_reused(svc):
    a = svc.create(ME)["id"]
    svc.forget(ME, a)
    assert svc.create(ME)["id"] != a


def test_i4_forget_clears_worklist_names(svc):
    cid = started(svc)
    svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "16")
    svc.request_visit(ME, cid)
    with svc.engine.begin() as c:
        wid = c.execute(db.worklist_items.insert().values(village_code="DEMO", survey="9", owner_name="x", source="csv")).inserted_primary_key[0]
    cid2 = svc.create(ME, worklist_item_id=wid)["id"]
    with svc.engine.begin() as c:
        c.execute(db.worklist_items.update().where(db.worklist_items.c.id == wid).values(note="in_progress: ..."))
    svc.forget(ME, cid)
    svc.forget(ME, cid2)
    with svc.engine.connect() as c:
        rows = c.execute(sa.select(db.worklist_items)).mappings().all()
    assert all(r["source"] != "whatsapp" for r in rows)
    [csv_row] = rows
    assert csv_row["status"] == "open" and csv_row["note"] is None and csv_row["case_id"] is None
