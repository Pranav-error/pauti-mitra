"""Process questions go to the Lyzr knowledge-base agent; facts about a family's own case never do."""
from fastapi.testclient import TestClient

import agent
from helpers import settings
from server import lyzr
from server.api import create_app
from test_agent_tools import tools  # noqa: F401  (fixture)
from test_api import client, app  # noqa: F401


class FakeLyzr:
    def __init__(self, answer="ಹೌದು, ಮದುವೆಯಾದ ಮಗಳೂ ವಾರಸುದಾರರು.", fail=False):
        self.answer, self.fail, self.asked = answer, fail, []

    def __call__(self, question, session_id):
        self.asked.append((question, session_id))
        if self.fail:
            raise TimeoutError("lyzr slow")
        return self.answer


def test_ask_returns_answer_with_source_and_note():
    h = lyzr.ProcessHelper(settings(LYZR_API_KEY="k", LYZR_AGENT_ID="a", LYZR_KB_ID="b"), run=FakeLyzr())
    r = h.ask("ಮದುವೆಯಾದ ಮಗಳು ವಾರಸುದಾರಳೇ?", "s1")
    assert r["answer"].startswith("ಹೌದು") and r["source"] == lyzr.SOURCE and lyzr.NOTE_KN in r["say_kn"]


def test_ask_failure_sends_family_to_the_office():
    h = lyzr.ProcessHelper(settings(LYZR_API_KEY="k", LYZR_AGENT_ID="a", LYZR_KB_ID="b"), run=FakeLyzr(fail=True))
    r = h.ask("how long?", "s1")
    assert r["answer"] is None and r["say_kn"] == lyzr.FALLBACK_KN


def test_not_configured_is_fallback_without_calling():
    fake = FakeLyzr()
    r = lyzr.ProcessHelper(settings(), run=fake).ask("how long?", "s1")
    assert r["say_kn"] == lyzr.FALLBACK_KN and fake.asked == []


def test_question_length_capped():
    fake = FakeLyzr()
    lyzr.ProcessHelper(settings(LYZR_API_KEY="k", LYZR_AGENT_ID="a", LYZR_KB_ID="b"), run=fake).ask("x" * 5000, "s1")
    assert len(fake.asked[0][0]) == lyzr.MAX_Q


def test_agent_tool_ask_procedure(tools, monkeypatch):
    fake = FakeLyzr()
    monkeypatch.setattr(tools.service, "process_helper", lyzr.ProcessHelper(
        settings(LYZR_API_KEY="k", LYZR_AGENT_ID="a", LYZR_KB_ID="b"), run=fake), raising=False)
    assert "ask_procedure" in {t["function"]["name"] for t in agent.TOOLS}
    r = tools.ask_procedure(question="ದಾಖಲೆಗಳು ಏನು ಬೇಕು?")
    assert r["say_kn"].startswith("ಹೌದು") and fake.asked[0][1] == f"case-{tools.case_id}"


def test_api_ask_needs_login_and_answers(app, monkeypatch):
    fake = FakeLyzr()
    app.state.service.process_helper = lyzr.ProcessHelper(
        settings(LYZR_API_KEY="k", LYZR_AGENT_ID="a", LYZR_KB_ID="b"), run=fake)
    assert TestClient(app).post("/api/ask", json={"question": "q"}).status_code == 401
    c = client(app)
    r = c.post("/api/ask", json={"question": "ಎಷ್ಟು ದಿನ?"})
    assert r.status_code == 200 and r.json()["source"] == lyzr.SOURCE
    assert c.post("/api/ask", json={"question": 5}).status_code == 422


def test_numbers_never_leave_our_server():
    fake = FakeLyzr()
    h = lyzr.ProcessHelper(settings(LYZR_API_KEY="k", LYZR_AGENT_ID="a", LYZR_KB_ID="b"), run=fake)
    h.ask("my phone 98450 12345, aadhaar 1234-5678-9012, survey 16 hissa 2", "s1")
    sent = fake.asked[0][0]
    assert "98450" not in sent and "9012" not in sent and "survey 16 hissa 2" in sent
