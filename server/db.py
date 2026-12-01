"""Tables (spec section 6). SQLAlchemy Core: SQLite now, PostgreSQL by changing DATABASE_URL."""
from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, LargeBinary, String, Table, Text

STAGES = ("new", "consented", "family_recorded", "land_found", "land_unchecked", "checked", "confirmed",
          "papers_ready", "visit_done", "in_progress", "other_transfer", "done")

metadata = sa.MetaData()


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _case_fk():
    return Column("case_id", Integer, ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)


users = Table("users", metadata,
              Column("id", Integer, primary_key=True), Column("name", String, nullable=False),
              Column("phone", String, unique=True, nullable=False), Column("role", String, nullable=False),
              Column("password", String, nullable=False), Column("active", Boolean, default=True, nullable=False))

assignments = Table("assignments", metadata,
                    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
                    Column("village_code", String, primary_key=True))

worklist_items = Table("worklist_items", metadata,
                       Column("id", Integer, primary_key=True), Column("village_code", String, nullable=False, index=True),
                       Column("survey", String), Column("hissa", String), Column("owner_name", String),
                       Column("source", String, nullable=False, default="csv"), Column("status", String, default="open"),
                       Column("case_id", Integer, ForeignKey("cases.id", ondelete="SET NULL")),
                       Column("note", Text),   # latest tracking alert, shown on the officer's work-list
                       Column("created_at", DateTime, default=now))

cases = Table("cases", metadata,
              Column("id", Integer, primary_key=True),
              Column("worklist_item_id", Integer, ForeignKey("worklist_items.id", ondelete="SET NULL", use_alter=True)),
              Column("village_code", String, index=True), Column("stage", String, nullable=False, default="new"),
              Column("review_reason", Text), Column("rules_version", String), Column("created_by", String),
              Column("created_at", DateTime, default=now),
              Column("consent_at", DateTime), Column("read_back_at", DateTime),
              Column("confirmed_at", DateTime), Column("confirmed_by", String),
              Column("visit_done_at", DateTime), Column("done_at", DateTime), Column("last_tracked_at", DateTime),
              Column("religion", String, default="hindu"), Column("will", Boolean, default=False),
              Column("dispute", Boolean, default=False), Column("ancestral", Boolean, default=False),
              Column("date_of_death", String), Column("applicant", String),
              Column("relinquish", JSON, default=list), Column("draft_id", String),
              sa.UniqueConstraint("worklist_item_id"),   # one case per work-list item (a double tap can't make two)
              sqlite_autoincrement=True)                 # never reuse a forgotten case's id (audit rows, file names)

persons = Table("persons", metadata,
                Column("id", Integer, primary_key=True), _case_fk(),
                Column("parent_id", Integer, ForeignKey("persons.id", ondelete="CASCADE")),
                Column("relation", String, nullable=False),   # deceased | spouse | mother | child
                Column("name", String, nullable=False), Column("sex", String), Column("alive", Boolean, default=True),
                Column("spouse_name", String), Column("position", Integer, default=0))

land = Table("land", metadata,
             _case_fk(), Column("id", Integer, primary_key=True),
             Column("village", String), Column("place_name", String),
             Column("dist", String), Column("taluk", String), Column("hobli", String), Column("vlg", String), Column("lgd", String),
             Column("survey", String), Column("hissa", String), Column("owners", JSON), Column("info", JSON),
             Column("deceased_on_rtc", Boolean), Column("checked_at", DateTime), Column("source", String))

checks = Table("checks", metadata,
               Column("id", Integer, primary_key=True), _case_fk(),
               Column("kind", String, nullable=False),   # blocker | ownership | tracking
               Column("name", String), Column("status", String), Column("detail", Text), Column("action", Text),
               Column("source", String), Column("fetched_at", DateTime, default=now))

heir_results = Table("heir_results", metadata,
                     Column("id", Integer, primary_key=True), _case_fk(),
                     Column("rules_version", String), Column("json", JSON), Column("needs_review_reason", Text),
                     Column("created_at", DateTime, default=now))

documents = Table("documents", metadata,
                  Column("id", Integer, primary_key=True), _case_fk(),
                  Column("kind", String, default="pack"), Column("path", String), Column("sha256", String),
                  Column("created_at", DateTime, default=now))

consents = Table("consents", metadata,
                 Column("id", Integer, primary_key=True), _case_fk(),
                 Column("given", Boolean), Column("by", String), Column("channel", String),
                 Column("at", DateTime, default=now), Column("withdrawn_at", DateTime))

# no foreign key: the audit trail outlives a forgotten case (rows carry no names)
audit_log = Table("audit_log", metadata,
                  Column("id", Integer, primary_key=True), Column("at", DateTime, default=now),
                  Column("actor", String, nullable=False), Column("case_id", Integer, index=True),
                  Column("action", String, nullable=False), Column("detail", Text))

# questions nobody could answer, so supervisors can add vetted answers; numbers stripped, kept 30 days
unanswered = Table("unanswered", metadata,
                   Column("id", Integer, primary_key=True), Column("at", DateTime, default=now, index=True),
                   Column("question", Text, nullable=False))

conversations = Table("conversations", metadata,
                      Column("id", Integer, primary_key=True),
                      Column("case_id", Integer, ForeignKey("cases.id", ondelete="SET NULL")),
                      Column("channel", String, default="whatsapp"), Column("sender_hash", String, index=True, unique=True),
                      Column("phone_enc", LargeBinary), Column("messages", JSON, default=list),
                      Column("pack_sent", Boolean, default=False), Column("updated_at", DateTime, default=now))


def connect(url: str) -> sa.Engine:
    kw = {}
    if url.startswith("sqlite"):
        kw["connect_args"] = {"check_same_thread": False}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kw["poolclass"] = sa.pool.StaticPool   # one shared in-memory database across threads
    e = sa.create_engine(url, **kw)
    if url.startswith("sqlite"):
        @sa.event.listens_for(e, "connect")
        def _fk(dbapi, _):
            dbapi.execute("PRAGMA foreign_keys=ON")
    metadata.create_all(e)
    return e
