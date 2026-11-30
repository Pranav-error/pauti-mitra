"""Process questions go to the Lyzr knowledge-base agent; facts about a family's own case never do."""
from fastapi.testclient import TestClient

import agent
from helpers import settings
from server import lyzr
from server.api import create_app
from test_agent_tools import tools  # noqa: F401  (fixture)
from test_api import client, app  # noqa: F401


class FakeLyzr:
    def __init__(self, answer="Yes, married daughters are heirs.", fail=False):
        self.answer, self.fail, self.asked = answer, fail, []

    def __call__(self, question, session_id):
        self.asked.append((question, session_id))
        if self.fail:
            raise TimeoutError("lyzr slow")
        return self.answer


KN = "ಹೌದು, ಮದುವೆಯಾದ ಹೆಣ್ಣುಮಕ್ಕಳು ಉತ್ತರಾಧಿಕಾರಿಗಳು."


def fake_translate(text):
    return KN


def ready(**kw):
    return lyzr.ProcessHelper(settings(LYZR_API_KEY="k", LYZR_AGENT_ID="a", LYZR_KB_ID="b"), **kw)


def test_ask_returns_english_and_kannada_with_source_and_note():
    r = ready(run=FakeLyzr(), translate=fake_translate).ask("ಮದುವೆಯಾದ ಮಗಳು ವಾರಸುದಾರಳೇ?", "s1")
    assert r["answer"].startswith("Yes") and r["answer_kn"] == KN and r["source"] == lyzr.SOURCE
    assert r["say_kn"] == f"{KN} {lyzr.NOTE_KN}"


def test_app_name_not_sent_to_translation():
    seen = []
    ready(run=FakeLyzr("No, Pauti Mitra does not divide the land."), translate=lambda t: seen.append(t) or KN).ask("q", "s")
    assert "Pauti Mitra" not in seen[0] and "ಪೌತಿ ಮಿತ್ರ" in seen[0]


def test_runaway_translation_falls_back_to_english():
    r = ready(run=FakeLyzr("No, the app does not divide the land. It is a separate step."),
              translate=lambda t: "ಕ್ಷಮಿಸಿ").ask("q", "s")
    assert r["answer_kn"] is None and r["say_kn"].startswith("No, the app")


def test_translation_error_falls_back_to_english():
    def boom(t):
        raise OSError("sarvam down")
    r = ready(run=FakeLyzr(), translate=boom).ask("q", "s")
    assert r["answer_kn"] is None and r["say_kn"].startswith("Yes")


def test_ask_failure_sends_family_to_the_office():
    r = ready(run=FakeLyzr(fail=True), translate=fake_translate).ask("how long?", "s1")
    assert r["answer"] is None and r["say_kn"] == lyzr.FALLBACK_KN


def test_not_configured_is_fallback_without_calling():
    fake = FakeLyzr()
    r = lyzr.ProcessHelper(settings(), run=fake).ask("how long?", "s1")
    assert r["say_kn"] == lyzr.FALLBACK_KN and fake.asked == []


def test_question_length_capped():
    fake = FakeLyzr()
    ready(run=fake, translate=fake_translate).ask("x" * 5000, "s1")
    assert len(fake.asked[0][0]) == lyzr.MAX_Q


def test_agent_tool_ask_procedure(tools, monkeypatch):
    fake = FakeLyzr()
    monkeypatch.setattr(tools.service, "process_helper", ready(run=fake, translate=fake_translate), raising=False)
    assert "ask_procedure" in {t["function"]["name"] for t in agent.TOOLS}
    r = tools.ask_procedure(question="ದಾಖಲೆಗಳು ಏನು ಬೇಕು?")
    assert r["say_kn"].startswith(KN) and fake.asked[0][1] == f"case-{tools.case_id}"


def test_api_ask_needs_login_and_answers(app, monkeypatch):
    fake = FakeLyzr()
    app.state.service.process_helper = ready(run=fake, translate=fake_translate)
    assert TestClient(app).post("/api/ask", json={"question": "q"}).status_code == 401
    c = client(app)
    r = c.post("/api/ask", json={"question": "ಎಷ್ಟು ದಿನ?"})
    assert r.status_code == 200 and r.json()["source"] == lyzr.SOURCE
    assert c.post("/api/ask", json={"question": 5}).status_code == 422


def test_numbers_never_leave_our_server():
    fake = FakeLyzr()
    h = ready(run=fake, translate=fake_translate)
    h.ask("my phone 98450 12345, aadhaar 1234-5678-9012, survey 16 hissa 2", "s1")
    sent = fake.asked[0][0]
    assert "98450" not in sent and "9012" not in sent and "survey 16 hissa 2" in sent


def test_guardrail_block_is_not_shown_as_an_answer():
    blocked = FakeLyzr(answer="[Content blocked: Prompt injection detected (confidence: 50.61% exceeds threshold: 30.0%)]")
    r = ready(run=blocked, translate=fake_translate).ask("q", "s1")
    assert r["answer"] is None and r["say_kn"] == lyzr.FALLBACK_KN


def test_other_scripts_in_translation_fall_back_to_english():
    r = ready(run=FakeLyzr("Confirm at the Nadakacheri for any additional requirements."),
              translate=lambda t: "ಹೆಚ್ಚಿನ ಅವಶ್ಯಕತೆಗಳಿಗಾಗಿ ನಾড়ಕೇರಿ ખાતે ಖಚಿತಪಡಿಸಿಕೊಳ್ಳುವುದು ಉತ್ತಮ.").ask("q", "s")
    assert r["answer_kn"] is None


def test_glossary_terms_go_in_as_kannada():
    seen = []
    ready(run=FakeLyzr("Object at the Nadakacheri; it becomes a revenue court case for the Tahsildar."),
          translate=lambda t: seen.append(t) or KN).ask("q", "s")
    assert "ನಾಡಕಚೇರಿ" in seen[0] and "ಕಂದಾಯ ನ್ಯಾಯಾಲಯ" in seen[0] and "ತಹಸೀಲ್ದಾರ್" in seen[0]
    assert "Nadakacheri" not in seen[0] and "revenue court" not in seen[0]
