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
