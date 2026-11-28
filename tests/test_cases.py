import os

import pytest
import sqlalchemy as sa

from helpers import settings
from server import db
from server.adapters import build
from server.cases import CaseNotFound, CaseService

ME = "user:1"
FAMILY = dict(deceased_name="ರಾಮಪ್ಪ", deceased_sex="M", religion="hindu", spouse="ಲಕ್ಷ್ಮಮ್ಮ",
              children=[{"name": "ರವಿ", "sex": "M", "alive": True}, {"name": "ಕಾವ್ಯ", "sex": "F", "alive": True}])


@pytest.fixture
def svc(tmp_path):
    s = settings(tmp_path)
    return CaseService(db.connect("sqlite://"), build(s), s)


def started(svc, **fam):
    cid = svc.create(ME)["id"]
    svc.consent(ME, cid, True)
    assert svc.record_family(ME, cid, draft_id=None, **{**FAMILY, **fam}).get("saved")
    return cid


def count(svc, table, cid=None):
    q = sa.select(sa.func.count()).select_from(table)
    if cid is not None:
        q = q.where(table.c.case_id == cid)
    with svc.engine.connect() as c:
        return c.execute(q).scalar()


def test_no_family_before_consent(svc):
    cid = svc.create(ME)["id"]
    assert svc.record_family(ME, cid, draft_id=None, **FAMILY) == {"error": "no consent yet"}
    assert count(svc, db.persons, cid) == 0


def test_ask_hissa_not_guess(svc):
    svc.adapters.land.hissas = ["1", "2"]
    cid = started(svc)
    r = svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "16")
    assert r["found"] is False and r["need_hissa"] == ["1", "2"]
    assert svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "16", hissa="2")["hissa"] == "2"


def test_heirs_widow_son_daughter(svc):
    cid = started(svc)
    h = {x["name"]: x["share"] for x in svc.compute_heirs(ME, cid)["heirs"]}
    assert h == {"ಲಕ್ಷ್ಮಮ್ಮ": "1/3", "ರವಿ": "1/3", "ಕಾವ್ಯ": "1/3"}
    with svc.engine.connect() as c:
        assert c.execute(sa.select(db.heir_results.c.rules_version)).scalar() == "hsa1956-2005+isa1925.v1"


def test_papers_need_readback_and_confirm(svc):
    cid = started(svc)
    svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "16")
    assert svc.make_papers(ME, cid) == {"error": "confirm first"}
    assert svc.confirm(ME, cid) == {"error": "read back first"}
    svc.read_back(ME, cid)
    svc.confirm(ME, cid)
    doc = svc.make_papers(ME, cid)["document_id"]
    assert svc.pack_bytes(cid)[:4] == b"%PDF" and doc
    assert svc.case_view(cid)["stage"] == "papers_ready"


def test_family_change_resets_confirmation(svc):
    cid = started(svc)
    svc.read_back(ME, cid)
    svc.confirm(ME, cid)
    svc.record_family(ME, cid, draft_id=None, **{**FAMILY, "spouse": None})
    assert svc.make_papers(ME, cid) == {"error": "confirm first"}
    assert svc.confirm(ME, cid) == {"error": "read back first"}


def test_owner_mismatch_flagged(svc):
    svc.adapters.land.owner_names = ["J.ಕೇಶವ A.ಜಯರಾಮು"]
    cid = started(svc)
    r = svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "16")
    assert r["found"] and r["deceased_on_rtc"] is False and "NOT" in r["say"]


def test_land_portal_down_continues(svc):
    svc.adapters.land.down = True
    cid = started(svc)
    r = svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "16")
    assert r["website_down"] is True
    assert svc.case_view(cid)["stage"] == "land_unchecked"
    assert svc.case_view(cid)["land"]["checked"] is False
    svc.read_back(ME, cid)
    svc.confirm(ME, cid)
    assert "document_id" in svc.make_papers(ME, cid)


def test_muslim_needs_review(svc):
    cid = started(svc, religion="muslim")
    r = svc.compute_heirs(ME, cid)
    assert "agricultural" in r["needs_review"]
    assert svc.case_view(cid)["review_reason"]


def test_forget_removes_rows_and_file(svc):
    cid = started(svc)
    svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "16")
    svc.read_back(ME, cid)
    svc.confirm(ME, cid)
    svc.make_papers(ME, cid)
    with svc.engine.connect() as c:
        path = c.execute(sa.select(db.documents.c.path)).scalar()
    assert os.path.exists(path)
    svc.forget(ME, cid)
    assert not os.path.exists(path) and count(svc, db.persons) == 0 and count(svc, db.land) == 0
    with pytest.raises(CaseNotFound):
        svc.case_view(cid)
    with svc.engine.connect() as c:
        rows = c.execute(sa.select(db.audit_log.c.action, db.audit_log.c.detail)).all()
    assert rows[-1].action == "forget" and all("ರಾಮಪ್ಪ" not in (r.detail or "") for r in rows)


def test_audit_row_per_action(svc):
    cid = started(svc)                              # create, consent, family
    svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "16")
    svc.check_blockers(ME, cid)
    svc.compute_heirs(ME, cid)
    with svc.engine.connect() as c:
        n = c.execute(sa.select(sa.func.count()).select_from(db.audit_log).where(db.audit_log.c.actor == ME)).scalar()
    assert n == 6


def test_family_save_idempotent(svc):
    cid = svc.create(ME)["id"]
    svc.consent(ME, cid, True)
    assert svc.record_family(ME, cid, draft_id="d-1", **FAMILY) == {"saved": True, "children": 2}
    assert svc.record_family(ME, cid, draft_id="d-1", **FAMILY) == {"saved": True, "duplicate": True}
    assert count(svc, db.persons, cid) == 4      # deceased, spouse, 2 children


def test_duplicate_names_rejected(svc):
    cid = svc.create(ME)["id"]
    svc.consent(ME, cid, True)
    kids = [{"name": "ರವಿ", "sex": "M", "alive": True}, {"name": "ರವಿ", "sex": "M", "alive": True}]
    assert svc.record_family(ME, cid, draft_id=None, **{**FAMILY, "children": kids}) == {"error": "names must be unique: ರವಿ"}


def test_readback_names_release_deed(svc):
    cid = started(svc, relinquish=["ಕಾವ್ಯ"])
    svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "16")
    rb = svc.read_back(ME, cid)["say_kn"]
    assert "ಬಿಡುಗಡೆ ಪತ್ರ" in rb and "ರಾಮಪ್ಪ" in rb and "16" in rb


def test_green_blockers_said_as_green(svc):
    cid = started(svc)
    svc.find_land(ME, cid, "ದೊಡ್ಡಮಸ್ಕಲ್", "16")
    assert "ಸಮಸ್ಯೆ ಇಲ್ಲ" in svc.check_blockers(ME, cid)["say_kn"]
    assert svc.case_view(cid)["stage"] == "checked"


def test_predeceased_son_tree_roundtrip(svc):
    kids = [{"name": "ಮೋಹನ", "sex": "M", "alive": False, "spouse": "ಶಾಂತ",
             "children": [{"name": "ಅರುಣ್", "sex": "M", "alive": True}]}]
    cid = started(svc, children=kids)
    v = svc.case_view(cid)
    assert v["children"][0]["spouse"] == "ಶಾಂತ" and v["children"][0]["children"][0]["name"] == "ಅರುಣ್"
