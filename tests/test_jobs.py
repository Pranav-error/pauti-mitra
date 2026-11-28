from datetime import timedelta

import pytest
import sqlalchemy as sa
from cryptography.fernet import Fernet

from helpers import settings
from server import db, jobs
from server.adapters import build
from server.cases import CaseService

SALE = {"kind": "(ಆ) ಕ್ರಯ", "status": "ಬಾಕಿಇದೆ", "surveys": ["16"]}
POUTHI = {"kind": "(ಅ) ಪೌತಿ", "status": "ಬಾಕಿಇದೆ", "surveys": ["16"]}


@pytest.fixture
def svc(tmp_path):
    s = settings(tmp_path)
    return CaseService(db.connect("sqlite://"), build(s), s)


def tracked_case(svc, stage="visit_done", phone=None, **case):
    """A case after the officer's visit, inserted directly (no PDF needed)."""
    with svc.engine.begin() as c:
        wid = c.execute(db.worklist_items.insert().values(village_code="DEMO", survey="16")).inserted_primary_key[0]
        cid = c.execute(db.cases.insert().values(stage=stage, village_code="DEMO", consent_at=db.now(), worklist_item_id=wid,
                                                 **case)).inserted_primary_key[0]
        c.execute(db.worklist_items.update().where(db.worklist_items.c.id == wid).values(case_id=cid))
        c.execute(db.persons.insert().values(case_id=cid, relation="deceased", name="ರಾಮಪ್ಪ", sex="M", alive=False))
        c.execute(db.persons.insert().values(case_id=cid, relation="child", name="ರವಿ", sex="M", alive=True))
        c.execute(db.land.insert().values(case_id=cid, village="ಊರು", dist="0", taluk="0", hobli="0", vlg="0", lgd="DEMO",
                                          survey="16", hissa="1", owners=[], checked_at=db.now()))
        if phone:
            enc = Fernet(svc.settings.fernet_key.encode()).encrypt(phone.encode())
            c.execute(db.conversations.insert().values(case_id=cid, sender_hash=f"h{cid}", phone_enc=enc, messages=[]))
    return cid


def stage(svc, cid):
    return svc.case_view(cid)["stage"]


def test_tracking_only_after_visit(svc):
    before = tracked_case(svc, stage="papers_ready")
    after = tracked_case(svc)
    svc.adapters.revenue.pending = [POUTHI]
    r = jobs.run_tracking(svc, svc.adapters, svc.settings, db.now())
    assert r["checked"] == 1 and stage(svc, before) == "papers_ready" and stage(svc, after) == "in_progress"


def test_tracking_skips_recently_tracked(svc):
    tracked_case(svc, last_tracked_at=db.now() - timedelta(days=2))
    assert jobs.run_tracking(svc, svc.adapters, svc.settings, db.now())["checked"] == 0


def test_tracking_spreads_over_week(svc):
    for _ in range(70):
        tracked_case(svc)
    assert jobs.run_tracking(svc, svc.adapters, svc.settings, db.now())["checked"] == 10


def test_stage_change_alerts_family_and_officer(svc):
    cid = tracked_case(svc, phone="919900000001")
    svc.adapters.revenue.pending = [POUTHI]
    r = jobs.run_tracking(svc, svc.adapters, svc.settings, db.now())
    assert r["changed"] == 1 and r["alerts"] == 1
    [(to, kind, text)] = svc.adapters.messaging.sent
    assert to == "919900000001" and "ಬಾಕಿ" in text and not text.startswith("⚠")
    with svc.engine.connect() as c:
        note = c.execute(sa.select(db.worklist_items.c.note).where(db.worklist_items.c.case_id == cid)).scalar()
    assert "in_progress" in note
    jobs.run_tracking(svc, svc.adapters, svc.settings, db.now() + timedelta(days=8))   # same stage next week: no new alert
    assert len(svc.adapters.messaging.sent) == 1


def test_other_transfer_alert_is_urgent(svc):
    tracked_case(svc, phone="919900000001")
    svc.adapters.revenue.pending = [SALE]
    jobs.run_tracking(svc, svc.adapters, svc.settings, db.now())
    assert svc.adapters.messaging.sent[0][2].startswith("⚠ ")


def test_tracking_portal_down_no_stage_change(svc):
    cid = tracked_case(svc, phone="919900000001")
    svc.adapters.revenue.down = True
    r = jobs.run_tracking(svc, svc.adapters, svc.settings, db.now())
    assert r == {"checked": 1, "changed": 0, "alerts": 0} and stage(svc, cid) == "visit_done"
    assert svc.case_view(cid)["tracking"][-1]["status"] == "unknown" and not svc.adapters.messaging.sent


def test_done_when_heirs_on_rtc(svc):
    cid = tracked_case(svc)
    svc.adapters.land.owner_names = ["ರವಿ ಬಿನ್ ಲೇ ರಾಮಪ್ಪ"]
    jobs.run_tracking(svc, svc.adapters, svc.settings, db.now())
    assert stage(svc, cid) == "done"


def test_retention_purges_after_90_days_only(svc):
    now = db.now()
    kept = tracked_case(svc, stage="done", done_at=now - timedelta(days=89))
    gone = tracked_case(svc, stage="done", done_at=now - timedelta(days=91))
    open_case = tracked_case(svc, stage="in_progress")
    assert jobs.run_retention(svc, svc.settings, now) == 1
    ids = {r[0] for r in svc.engine.connect().execute(sa.select(db.cases.c.id))}
    assert ids == {kept, open_case} and gone not in ids


def test_scheduler_starts_with_app_when_enabled(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from server.api import create_app
    started = []
    monkeypatch.setattr(jobs, "start_scheduler", lambda *a: started.append(a))
    with TestClient(create_app(settings(tmp_path, PAUTI_JOBS="1"))):
        pass
    with TestClient(create_app(settings(tmp_path))):
        pass
    assert len(started) == 1
