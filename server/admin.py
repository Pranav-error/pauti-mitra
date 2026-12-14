"""Admin CLI.

  python -m server.admin add-user --name N --phone P --role officer --password X --village CODE [--village CODE]
  python -m server.admin import-worklist FILE.csv      (columns village_code,survey,hissa,owner_name; Excel BOM ok)
  python -m server.admin seed-demo                     (officer demo/demo, village DEMO, 3 made-up work-list items)
  python -m server.admin backup OUT_FILE               (SQLite online backup, encrypted with PAUTI_FERNET_KEY)
  python -m server.admin restore IN_FILE               (into DATABASE_URL; refuses to overwrite an existing database)
"""
import argparse
import csv
import io
import os
import sqlite3
import tempfile

import sqlalchemy as sa
from cryptography.fernet import Fernet

from server import auth, db
from server.config import load_settings

COLS = ("village_code", "survey", "hissa", "owner_name")


def import_worklist(engine, data: bytes, source="csv") -> int:
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    if rows and not set(COLS) <= set(rows[0]):
        raise ValueError(f"CSV needs columns {','.join(COLS)}")
    with engine.begin() as c:
        for r in rows:
            if (r.get("village_code") or "").strip():
                c.execute(db.worklist_items.insert().values(source=source, **{k: (r[k] or "").strip() for k in COLS}))
    return sum(1 for r in rows if (r.get("village_code") or "").strip())


def seed_demo(engine):
    with engine.connect() as c:
        if c.execute(sa.select(db.users.c.id).where(db.users.c.phone == "demo")).first():
            return
    auth.add_user(engine, name="Demo officer", phone="demo", role="officer", password="demo", villages=["DEMO"])
    demo = "village_code,survey,hissa,owner_name\nDEMO,16,1,ರಾಮಪ್ಪ · Ramappa (sample)\nDEMO,23,2,ಸಿದ್ದಮ್ಮ · Siddamma (sample)\nDEMO,41,1,ಹನುಮಯ್ಯ · Hanumayya (sample)\n"
    import_worklist(engine, demo.encode(), source="demo")


def _sqlite_path(url):
    if not url.startswith("sqlite:///") or url == "sqlite:///:memory:":
        raise ValueError("backup/restore here is for a SQLite file; for PostgreSQL use pg_dump")
    return url[len("sqlite:///"):]


def backup(url, fernet_key, out_path):
    src = sqlite3.connect(_sqlite_path(url))
    with tempfile.TemporaryDirectory() as d:
        snap = os.path.join(d, "snap.db")
        dst = sqlite3.connect(snap)
        with dst:
            src.backup(dst)   # consistent copy while the server keeps running
        dst.close()
        src.close()
        data = open(snap, "rb").read()
    with open(out_path, "wb") as f:
        f.write(Fernet(fernet_key.encode()).encrypt(data))


def restore(url, fernet_key, in_path):
    path = _sqlite_path(url)
    if os.path.exists(path):
        raise FileExistsError(f"{path} exists; restore into a new path, then swap it in")
    data = Fernet(fernet_key.encode()).decrypt(open(in_path, "rb").read())
    with open(path, "wb") as f:
        f.write(data)


def main(argv=None):
    p = argparse.ArgumentParser(prog="server.admin")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add-user")
    for f in ("--name", "--phone", "--role", "--password"):
        a.add_argument(f, required=True)
    a.add_argument("--village", action="append", default=[])
    sub.add_parser("import-worklist").add_argument("file")
    sub.add_parser("seed-demo")
    sub.add_parser("backup").add_argument("file")
    sub.add_parser("restore").add_argument("file")
    args = p.parse_args(argv)
    s = load_settings()
    if args.cmd == "backup":
        return backup(s.database_url, s.fernet_key, args.file)
    if args.cmd == "restore":
        return restore(s.database_url, s.fernet_key, args.file)
    engine = db.connect(s.database_url)
    if args.cmd == "add-user":
        print("user", auth.add_user(engine, name=args.name, phone=args.phone, role=args.role, password=args.password, villages=args.village))
    elif args.cmd == "import-worklist":
        print("imported", import_worklist(engine, open(args.file, "rb").read()))
    else:
        seed_demo(engine)
        print("demo seeded")


if __name__ == "__main__":
    main()
