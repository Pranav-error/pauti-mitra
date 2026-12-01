"""Background jobs: tracking after the visit (spread over the week, alerts on change) and the retention purge."""
import math
import threading
import time
from datetime import timedelta

import sqlalchemy as sa
from cryptography.fernet import Fernet

import tracker
from server import db
from server.cases import TRACKED

ACTOR = "job:tracker"


def _alert(service, adapters, settings, cid, st):
    text = ("⚠ " if st == "other_transfer" else "") + tracker.SAY[st]
    with service.engine.begin() as c:
        c.execute(db.worklist_items.update().where(db.worklist_items.c.case_id == cid).values(note=f"{st}: {text}"))
        enc = c.execute(sa.select(db.conversations.c.phone_enc).where(db.conversations.c.case_id == cid)).scalar()
    if enc:
        adapters.messaging.send_text(Fernet(settings.fernet_key.encode()).decrypt(enc).decode(), text)


def run_tracking(service, adapters, settings, now) -> dict:
    c_ = db.cases
    with service.engine.connect() as c:
        total = c.execute(sa.select(sa.func.count()).select_from(c_).where(c_.c.stage.in_(TRACKED))).scalar()
        due = [r[0] for r in c.execute(
            sa.select(c_.c.id).where(c_.c.stage.in_(TRACKED),
                                     sa.or_(c_.c.last_tracked_at.is_(None), c_.c.last_tracked_at < now - timedelta(days=settings.track_interval_days)))
            .order_by(c_.c.last_tracked_at.is_not(None), c_.c.last_tracked_at, c_.c.id)
            .limit(math.ceil(total / 7)))]
    out = {"checked": 0, "changed": 0, "alerts": 0}
    for cid in due:
        r = service.track(ACTOR, cid)
        out["checked"] += 1
        if r.get("changed"):
            out["changed"] += 1
            _alert(service, adapters, settings, cid, r["case_stage"])
            out["alerts"] += 1
    return out


def run_retention(service, settings, now) -> int:
    with service.engine.connect() as c:
        old = [r[0] for r in c.execute(sa.select(db.cases.c.id).where(
            db.cases.c.stage == "done", db.cases.c.done_at < now - timedelta(days=settings.retention_days)))]
    for cid in old:
        service.forget("job:retention", cid)
    with service.engine.begin() as c:
        c.execute(db.unanswered.delete().where(db.unanswered.c.at < now - timedelta(days=30)))
    return len(old)


def start_scheduler(service, adapters, settings, interval_s: int = 86400):
    """Daily: ceil(total/7) cases a day = every tracked case about once a week."""
    def loop():
        while True:
            try:
                run_retention(service, settings, db.now())
                run_tracking(service, adapters, settings, db.now())
            except Exception as e:  # noqa: BLE001 - keep the scheduler alive
                print("job failed:", type(e).__name__, flush=True)
            time.sleep(interval_s)
    t = threading.Thread(target=loop, daemon=True, name="jobs")
    t.start()
    return t
