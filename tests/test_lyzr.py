"""Process questions: Lyzr only picks which vetted answer fits; the words families see are always our reviewed text."""
import json
from pathlib import Path

from fastapi.testclient import TestClient

import agent
from helpers import settings
from server import lyzr
from test_agent_tools import tools  # noqa: F401  (fixture)
from test_api import client, app  # noqa: F401

FAQ = {f["id"]: f for f in json.loads((Path(__file__).parents[1] / "kb" / "faq.json").read_text())}


class FakeLyzr:
    def __init__(self, reply='{"id": "married-daughter"}', fail=False):
        self.reply, self.fail, self.asked = reply, fail, []

    def __call__(self, message):
        self.asked.append(message)
        if self.fail:
            raise TimeoutError("lyzr slow")
        return self.reply


def ready(fake):
    return lyzr.ProcessHelper(settings(LYZR_API_KEY="k", LYZR_AGENT_ID="a"), run=fake)


def test_answer_is_the_vetted_text_verbatim():
    r = ready(FakeLyzr()).ask("ಮದುವೆ ಆಗಿರೋ ಮಗಳಿಗೂ ಪಾಲು ಉಂಟಾ?")
    f = FAQ["married-daughter"]
    assert (r["id"], r["answer"], r["answer_kn"], r["question_kn"]) == ("married-daughter", f["a_en"], f["a_kn"], f["q_kn"])
    assert r["say_kn"] == f"{f['a_kn']} {lyzr.NOTE_KN}" and r["source"] == lyzr.SOURCE


def test_lyzr_reply_in_a_code_fence_still_matches():
    assert ready(FakeLyzr('```json\n{"id": "documents"}\n```')).ask("q")["id"] == "documents"


def test_none_unknown_or_garbage_goes_to_the_office():
    for reply in ('{"id": "none"}', '{"id": "made-up"}', "Married daughters get nothing", "", None,
                  "[Content blocked: Prompt injection detected]"):
        r = ready(FakeLyzr(reply)).ask("q")
        assert r["answer"] is None and r["say_kn"] == lyzr.FALLBACK_KN, reply


def test_failure_goes_to_the_office():
    assert ready(FakeLyzr(fail=True)).ask("q")["say_kn"] == lyzr.FALLBACK_KN


def test_not_configured_is_fallback_without_calling():
    fake = FakeLyzr()
    assert lyzr.ProcessHelper(settings(), run=fake).ask("q")["say_kn"] == lyzr.FALLBACK_KN and fake.asked == []


def test_menu_sent_every_time_so_it_cannot_go_stale():
    fake = FakeLyzr()
    ready(fake).ask("ಎಷ್ಟು ದಿನ?")
    assert all(f"{i}: {f['q_en']}" in fake.asked[0] for i, f in FAQ.items()) and "ಎಷ್ಟು ದಿನ?" in fake.asked[0]


def test_question_length_capped_and_numbers_never_leave_our_server():
    fake = FakeLyzr()
    h = ready(fake)
    h.ask("x" * 5000)
    assert fake.asked[0].count("x") == lyzr.MAX_Q
    h.ask("my phone 98450 12345, aadhaar 1234-5678-9012, survey 16 hissa 2")
    assert "98450" not in fake.asked[1] and "9012" not in fake.asked[1] and "survey 16 hissa 2" in fake.asked[1]


def test_every_entry_has_kannada_and_unique_id():
    assert len(FAQ) >= 23
    for f in FAQ.values():
        assert f["q_en"] and f["a_en"] and f["q_kn"] and f["a_kn"] and "kn_reviewed" in f


def test_agent_tool_ask_procedure(tools, monkeypatch):
    monkeypatch.setattr(tools.service, "process_helper", ready(FakeLyzr()), raising=False)
    assert "ask_procedure" in {t["function"]["name"] for t in agent.TOOLS}
    assert tools.ask_procedure(question="ದಾಖಲೆಗಳು ಏನು ಬೇಕು?")["say_kn"].startswith(FAQ["married-daughter"]["a_kn"])


def test_api_ask_needs_login_and_answers(app):
    app.state.service.process_helper = ready(FakeLyzr())
    assert TestClient(app).post("/api/ask", json={"question": "q"}).status_code == 401
    c = client(app)
    r = c.post("/api/ask", json={"question": "ಎಷ್ಟು ದಿನ?"})
    assert r.status_code == 200 and r.json()["id"] == "married-daughter"
    assert c.post("/api/ask", json={"question": 5}).status_code == 422


def test_tapped_common_question_answers_without_lyzr(app):
    fake = FakeLyzr(fail=True)   # would fail if it were called
    app.state.service.process_helper = ready(fake)
    assert TestClient(app).get("/api/faq").status_code == 401
    c = client(app)
    menu = c.get("/api/faq").json()
    assert [m["id"] for m in menu] == list(FAQ) and all(m["q_en"] and m["q_kn"] for m in menu)
    r = c.post("/api/ask", json={"id": "documents"}).json()
    f = FAQ["documents"]
    assert (r["id"], r["answer"], r["answer_kn"]) == ("documents", f["a_en"], f["a_kn"])
    assert r["audio_url"] == "/api/ask/audio/documents" and fake.asked == []
    assert c.post("/api/ask", json={"id": "made-up"}).status_code == 422
    assert c.post("/api/ask", json={"id": 5}).status_code == 422


# ---- daily cap, unanswered log, voice ----
import sqlalchemy as sa  # noqa: E402
from datetime import timedelta  # noqa: E402
from server import db, jobs  # noqa: E402
from server.lyzr import ProcessHelper  # noqa: E402
from test_api import app as _app  # noqa: E402,F401


def test_daily_cap_stops_calls(app):
    fake = FakeLyzr()
    h = ProcessHelper(settings(LYZR_API_KEY="k", LYZR_AGENT_ID="a", ASK_DAILY_CAP="2"), run=fake)
    assert [h.ask("q")["id"] for _ in range(3)] == ["married-daughter", "married-daughter", None] and len(fake.asked) == 2


def test_unanswered_questions_reach_the_supervisor_without_numbers(app):
    app.state.service.process_helper = ProcessHelper(app.state.service.settings, run=FakeLyzr('{"id": "none"}'),
                                                     engine=app.state.engine)
    object.__setattr__(app.state.service.process_helper, "ready", True)
    c = client(app)
    for _ in range(2):
        c.post("/api/ask", json={"question": "ಬೆಳೆ ವಿಮೆ ಹೇಗೆ? call 98450 12345"})
    app.state.service.process_helper._run = FakeLyzr()   # matched questions are not logged
    c.post("/api/ask", json={"question": "ಮಗಳು ವಾರಸುದಾರಳಾ?"})
    d = client(app, "sup").get("/api/dashboard").json()
    assert d["unanswered"] == [{"question": "ಬೆಳೆ ವಿಮೆ ಹೇಗೆ? call [number]", "count": 2}]


def test_unanswered_purged_after_30_days(app):
    with app.state.engine.begin() as cn:
        cn.execute(db.unanswered.insert(), [{"question": "old", "at": db.now() - timedelta(days=31)},
                                            {"question": "new", "at": db.now()}])
    jobs.run_retention(app.state.service, app.state.service.settings, db.now())
    with app.state.engine.connect() as cn:
        assert [r[0] for r in cn.execute(sa.select(db.unanswered.c.question))] == ["new"]


class FakeVoice:
    def __init__(self):
        self.spoken = []

    def stt(self, audio, filename):
        assert audio == b"AUDIO" and filename == "q.webm"
        return "ಮಗಳು ವಾರಸುದಾರಳಾ?"

    def tts(self, text):
        self.spoken.append(text)
        return b"MP3"


def test_voice_question_gets_vetted_answer_and_cached_speech(app):
    v = FakeVoice()
    app.state.service.process_helper = ProcessHelper(app.state.service.settings, run=FakeLyzr(), stt=v.stt, tts=v.tts)
    object.__setattr__(app.state.service.process_helper, "ready", True)
    assert TestClient(app).post("/api/ask/voice", files={"audio": ("q.webm", b"AUDIO")}).status_code == 401
    c = client(app)
    r = c.post("/api/ask/voice", files={"audio": ("q.webm", b"AUDIO")}).json()
    assert r["transcript"] == "ಮಗಳು ವಾರಸುದಾರಳಾ?" and r["id"] == "married-daughter"
    for _ in range(2):
        a = c.get(r["audio_url"])
        assert a.status_code == 200 and a.content == b"MP3" and a.headers["content-type"] == "audio/mpeg"
    assert v.spoken == [FAQ["married-daughter"]["a_kn"] + " " + lyzr.NOTE_KN]   # spoken once, then cached
    assert c.get("/api/ask/audio/../../etc").status_code == 404 and c.get("/api/ask/audio/nope").status_code == 404
    assert c.post("/api/ask/voice", files={"audio": ("q.webm", b"x" * (2_000_001))}).status_code == 413


def test_text_answer_also_offers_speech(app):
    app.state.service.process_helper = ProcessHelper(app.state.service.settings, run=FakeLyzr(), tts=lambda t: b"MP3")
    object.__setattr__(app.state.service.process_helper, "ready", True)
    r = client(app).post("/api/ask", json={"question": "q"}).json()
    assert r["audio_url"] == "/api/ask/audio/married-daughter"


def test_audio_suffix_for_sarvam():
    # Safari records audio/mp4; Sarvam rejects ".mp4" as video but takes the same bytes as ".m4a" (checked live 2026-12-01)
    assert [lyzr._suffix(n) for n in ("q.webm", "q.mp4", "q.ogg", "q", "../x.exe;rm")] == [".webm", ".m4a", ".ogg", ".webm", ".webm"]
