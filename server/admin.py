"""Admin CLI.

  python -m server.admin add-user --name N --phone P --role officer --password X --village CODE [--village CODE]
  python -m server.admin import-worklist FILE.csv      (columns village_code,survey,hissa,owner_name; Excel BOM ok)
  python -m server.admin seed-demo                     (officer demo/demo, village DEMO, 3 made-up work-list items)
"""
import argparse
import csv
import io

import sqlalchemy as sa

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
    demo = "village_code,survey,hissa,owner_name\nDEMO,16,1,ರಾಮಪ್ಪ (ಮಾದರಿ)\nDEMO,23,2,ಸಿದ್ದಮ್ಮ (ಮಾದರಿ)\nDEMO,41,1,ಹನುಮಯ್ಯ (ಮಾದರಿ)\n"
    import_worklist(engine, demo.encode(), source="demo")


def main(argv=None):
    p = argparse.ArgumentParser(prog="server.admin")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add-user")
    for f in ("--name", "--phone", "--role", "--password"):
        a.add_argument(f, required=True)
    a.add_argument("--village", action="append", default=[])
    sub.add_parser("import-worklist").add_argument("file")
    sub.add_parser("seed-demo")
    args = p.parse_args(argv)
    engine = db.connect(load_settings().database_url)
    if args.cmd == "add-user":
        print("user", auth.add_user(engine, name=args.name, phone=args.phone, role=args.role, password=args.password, villages=args.village))
    elif args.cmd == "import-worklist":
        print("imported", import_worklist(engine, open(args.file, "rb").read()))
    else:
        seed_demo(engine)
        print("demo seeded")


if __name__ == "__main__":
    main()
