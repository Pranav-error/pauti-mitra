from server import auth, db


def test_password_roundtrip():
    h = auth.hash_password("ಗುಟ್ಟು-123")
    assert h.startswith("scrypt$") and auth.check_password("ಗುಟ್ಟು-123", h)


def test_wrong_password_false():
    assert not auth.check_password("nope", auth.hash_password("right"))


def test_token_roundtrip_and_expired():
    t = auth.make_token(7, "s", ttl_s=60)
    assert auth.read_token(t, "s") == 7
    assert auth.read_token(t, "s", now=10**12) is None


def test_token_tampered_none():
    t = auth.make_token(7, "s")
    uid, exp, sig = t.split(".")
    assert auth.read_token(f"8.{exp}.{sig}", "s") is None
    assert auth.read_token(t, "other-secret") is None
    assert auth.read_token("garbage", "s") is None


def test_login_limiter_blocks_after_5():
    now = [0.0]
    lim = auth.LoginLimiter(5, 900, clock=lambda: now[0])
    for _ in range(5):
        assert lim.allowed("p")
        lim.fail("p")
    assert not lim.allowed("p") and lim.allowed("other")
    now[0] = 901
    assert lim.allowed("p")


def test_officer_villages_scoped():
    e = db.connect("sqlite://")
    o = auth.add_user(e, name="o", phone="1", role="officer", password="x", villages=["V1"])
    s = auth.add_user(e, name="s", phone="2", role="supervisor", password="x", villages=[])
    assert auth.villages_for(e, auth.get_user(e, o)) == {"V1"}
    assert auth.villages_for(e, auth.get_user(e, s)) is None


def test_seed_demo_and_import(tmp_path):
    from server import admin
    e = db.connect("sqlite://")
    admin.seed_demo(e)
    assert auth.login(e, "demo", "demo")["role"] == "officer"
    f = tmp_path / "w.csv"
    f.write_bytes("﻿village_code,survey,hissa,owner_name\nDEMO,17,2,ಸಿದ್ದಪ್ಪ\n".encode())
    assert admin.import_worklist(e, f.read_bytes()) == 1
