"""Officer login: scrypt passwords, HMAC-signed session cookie, a login limiter, roles and village scope."""
import hashlib
import hmac
import os
import threading
import time

import sqlalchemy as sa

from server import db

ROLES = ("operator", "officer", "supervisor", "admin")
SCOPED = {"operator", "officer"}
COOKIE = "pm_session"


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${h.hex()}"


def check_password(pw: str, stored: str) -> bool:
    try:
        _, salt, h = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    except ValueError:
        return False
    return hmac.compare_digest(got.hex(), h)


def _sig(msg: str, secret: str) -> str:
    return hmac.new(secret.encode(), msg.encode(), hashlib.sha256).hexdigest()


def make_token(user_id: int, secret: str, ttl_s: int = 43200) -> str:
    msg = f"{user_id}.{int(time.time()) + ttl_s}"
    return f"{msg}.{_sig(msg, secret)}"


def read_token(token: str, secret: str, now: float | None = None) -> int | None:
    try:
        uid, exp, sig = token.split(".")
        ok = hmac.compare_digest(sig, _sig(f"{uid}.{exp}", secret)) and (now or time.time()) < int(exp)
        return int(uid) if ok else None
    except (ValueError, AttributeError):
        return None


class LoginLimiter:
    """Sliding window per key. Also reused as the per-user API limit."""
    # ponytail: in-process; one server instance. Move to the database if we run several.
    def __init__(self, max_fails: int = 5, window_s: int = 900, clock=time.monotonic):
        self.max, self.window, self.clock, self.d, self.lock = max_fails, window_s, clock, {}, threading.Lock()

    def _recent(self, key):
        t = self.clock()
        self.d[key] = [x for x in self.d.get(key, []) if t - x < self.window]
        return self.d[key]

    def allowed(self, key) -> bool:
        with self.lock:
            return len(self._recent(key)) < self.max

    def fail(self, key):
        with self.lock:
            self._recent(key).append(self.clock())

    def reset(self, key):
        with self.lock:
            self.d.pop(key, None)


def add_user(engine, *, name, phone, role, password, villages=()):
    if role not in ROLES:
        raise ValueError(f"role must be one of {ROLES}")
    with engine.begin() as c:
        uid = c.execute(db.users.insert().values(name=name, phone=phone, role=role, password=hash_password(password),
                                                 active=True)).inserted_primary_key[0]
        for v in villages:
            c.execute(db.assignments.insert().values(user_id=uid, village_code=v))
    return uid


def get_user(engine, uid):
    with engine.connect() as c:
        r = c.execute(sa.select(db.users).where(db.users.c.id == uid, db.users.c.active.is_(True))).mappings().first()
    return {k: r[k] for k in ("id", "name", "phone", "role")} if r else None


def login(engine, phone, password):
    with engine.connect() as c:
        r = c.execute(sa.select(db.users).where(db.users.c.phone == phone, db.users.c.active.is_(True))).mappings().first()
    if not r:
        check_password(password, hash_password("x"))   # same time whether or not the user exists
        return None
    return get_user(engine, r["id"]) if check_password(password, r["password"]) else None


def villages_for(engine, user) -> set[str] | None:
    if user["role"] not in SCOPED:
        return None
    with engine.connect() as c:
        return {v for (v,) in c.execute(sa.select(db.assignments.c.village_code).where(db.assignments.c.user_id == user["id"]))}
