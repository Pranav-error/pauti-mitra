import time

import bhoomi
from helpers import settings
from server.adapters import build
from server.adapters.limits import RateLimiter, TTLCache
from server.ports import Place

PLACE = Place(village="ದೊಡ್ಡಮಸ್ಕಲ್", dist="29", taluk="1", hobli="2", vlg="41", lgd="000")


def test_demo_land_found():
    r = build(settings()).land.lookup(PLACE, "16", "1")
    assert r.found is True and r.owners[0]["extent"] == "2.30.0"


def test_demo_place_is_marked_not_real():
    [p] = build(settings()).survey_index.locate("ಎಲ್ಲಿಯೋ", "16")
    assert p.place_name == "DEMO RECORD, not real"


def test_demo_blockers_green():
    bs = build(settings()).revenue.blockers(PLACE, "16")
    assert bs and all(b["status"] == "green" for b in bs)


def test_rate_limiter_spaces_calls():
    rl = RateLimiter(10.0)
    t = time.monotonic()
    for _ in range(3):
        rl.wait("bhoomi")
    assert time.monotonic() - t >= 0.2
    t = time.monotonic()
    rl.wait("echawadi")
    assert time.monotonic() - t < 0.05


def test_ttl_cache_expires():
    now = [0.0]
    c = TTLCache(86400, clock=lambda: now[0])
    c.put(("bhoomi", "16"), "x")
    now[0] = 86399
    assert c.get(("bhoomi", "16")) == "x"
    now[0] = 86401
    assert c.get(("bhoomi", "16")) is None


def test_public_land_portal_down(monkeypatch):
    def down(*a, **k):
        raise OSError("timeout")
    monkeypatch.setattr(bhoomi, "open_survey", down)
    r = build(settings(adapters="public")).land.lookup(PLACE, "16", "1")
    assert r.website_down is True and r.found is False
