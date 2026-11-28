import sqlalchemy as sa

from server import db

TABLES = {"users", "assignments", "worklist_items", "cases", "persons", "land", "checks", "heir_results",
          "documents", "consents", "audit_log", "conversations"}


def test_connect_creates_tables():
    e = db.connect("sqlite://")
    assert TABLES <= set(sa.inspect(e).get_table_names())


def test_persons_cascade_delete():
    e = db.connect("sqlite://")
    with e.begin() as c:
        cid = c.execute(db.cases.insert().values(stage="new")).inserted_primary_key[0]
        c.execute(db.persons.insert().values(case_id=cid, relation="child", name="ರವಿ", sex="M", alive=True))
        c.execute(db.checks.insert().values(case_id=cid, kind="blocker", status="green"))
        c.execute(db.audit_log.insert().values(case_id=cid, actor="user:1", action="create"))
        c.execute(db.cases.delete().where(db.cases.c.id == cid))
        assert c.execute(sa.select(sa.func.count()).select_from(db.persons)).scalar() == 0
        assert c.execute(sa.select(sa.func.count()).select_from(db.checks)).scalar() == 0
        assert c.execute(sa.select(sa.func.count()).select_from(db.audit_log)).scalar() == 1   # audit outlives the case
