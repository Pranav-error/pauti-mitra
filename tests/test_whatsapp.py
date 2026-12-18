import hashlib
import hmac
import json

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from helpers import settings
from server import db, whatsapp as wa
from server.api import create_app

PHONE = "919900000001"
WA = dict(WA_TOKEN="t", WA_PHONE_ID="p", WA_APP_SECRET="s3cret", WA_VERIFY="v")


class FakeGraph:
    def __init__(self):
        self.sent = []

    def send(self, to, kind, payload):
        self.sent.append((to, kind, payload))

    def download_media(self, mid):
        return b"OggS-fake"

    def upload_media(self, data, mime, filename):
        assert PHONE not in filename
        return f"media-{mime}"


def fake_chat(tools, messages, client, log=print):
    tools.record_consent(given=True)
    if "papers" in messages[-1]["content"]:
        tools.record_family(deceased_name="ರಾಮಪ್ಪ", deceased_sex="M", spouse_alive=False, mother_alive=False, children=[{"name": "ರವಿ", "sex": "M", "alive": True}])
        tools.find_land(village="ದೊಡ್ಡಮಸ್ಕಲ್", survey="16")
        tools.read_back()
        tools.confirm_details()
        assert "document_id" in tools.make_papers()
    return "ಸರಿ"


@pytest.fixture
def env(tmp_path, monkeypatch):
    app = create_app(settings(tmp_path, **WA))
    g = FakeGraph()
    monkeypatch.setattr(wa.voice, "stt", lambda c, path: "ನಮಸ್ಕಾರ")
    monkeypatch.setattr(wa.voice, "tts", lambda c, text, out: open(out, "wb").write(b"ID3"))

    def turn(wa_id, msg):
        wa.handle_message(app.state.service, app.state.settings, g, wa_id, msg, sarvam=None, chat=fake_chat)
    return app, g, turn


def sig(body, secret=b"s3cret"):
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


def test_handshake(env):
    c = TestClient(env[0])
    assert c.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "v", "hub.challenge": "42"}).text == "42"
    assert c.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "no", "hub.challenge": "42"}).status_code == 403


def test_signed_post_queued_forged_403(env):
    app = env[0]
    c = TestClient(app)
    hook = {"entry": [{"changes": [{"value": {"messages": [{"from": PHONE, "type": "text", "text": {"body": "hi"}}]}},
                                   {"value": {"statuses": [{"status": "read"}]}}]}]}
    body = json.dumps(hook).encode()
    assert c.post("/webhook", content=body, headers={"X-Hub-Signature-256": sig(body)}).status_code == 200
    assert app.state.wa_jobs.qsize() == 1                       # the status update is not a job
    assert c.post("/webhook", content=body, headers={"X-Hub-Signature-256": sig(body, b"wrong")}).status_code == 403
    assert c.post("/webhook", content=body).status_code == 403


def test_voice_in_text_and_audio_out(env):
    _, g, turn = env
    turn(PHONE, {"type": "audio", "audio": {"id": "m1"}})
    assert [k for _, k, _ in g.sent] == ["text", "audio"]


def test_pdf_sent_once(env):
    _, g, turn = env
    turn(PHONE, {"type": "text", "text": {"body": "papers please"}})
    assert [k for _, k, _ in g.sent] == ["text", "document"]
    g.sent.clear()
    turn(PHONE, {"type": "text", "text": {"body": "thanks"}})
    assert [k for _, k, _ in g.sent] == ["text"]


def test_same_sender_same_case(env):
    app, _, turn = env
    turn(PHONE, {"type": "text", "text": {"body": "a"}})
    turn(PHONE, {"type": "text", "text": {"body": "b"}})
    with app.state.engine.connect() as c:
        conv = c.execute(sa.select(db.conversations)).mappings().one()
        assert c.execute(sa.select(sa.func.count()).select_from(db.cases)).scalar() == 1
    assert [m["content"] for m in conv["messages"] if m["role"] == "user"] == ["a", "b"]


def test_sticker_polite_text(env):
    _, g, turn = env
    turn("919900000002", {"type": "sticker"})
    assert g.sent and g.sent[0][1] == "text"


def test_no_plain_phone_in_db(env):
    app, _, turn = env
    turn(PHONE, {"type": "text", "text": {"body": "papers please"}})
    with app.state.engine.connect() as c:
        for t in db.metadata.sorted_tables:
            for row in c.execute(sa.select(t)):
                assert PHONE not in json.dumps([str(v) for v in row], ensure_ascii=False), t.name
        enc = c.execute(sa.select(db.conversations.c.phone_enc)).scalar()
    assert wa.phone_of(app.state.settings, enc) == PHONE      # still reachable for replies


def test_yes_no_buttons_and_kannada_only_voice(tmp_path, monkeypatch):
    app = create_app(settings(tmp_path, **WA))
    g, spoken = FakeGraph(), []
    monkeypatch.setattr(wa.voice, "stt", lambda c, path: "ಹೌದು")
    monkeypatch.setattr(wa.voice, "tts", lambda c, text, out: (spoken.append(text), open(out, "wb").write(b"ID3")))
    seen = []

    def chat(tools, messages, client, log=print):
        seen.append(messages[-1]["content"])
        return "ಸರಿನಾ?\n\nIn English: Is that okay?\n[YES_NO]"
    turn = lambda m: wa.handle_message(app.state.service, app.state.settings, g, PHONE, m, sarvam=None, chat=chat)
    turn({"type": "audio", "audio": {"id": "m1"}})
    (_, kind, body), (_, kind2, _) = g.sent
    assert kind == "interactive" and "[YES_NO]" not in body["body"]["text"] and "Is that okay?" in body["body"]["text"]
    assert kind2 == "audio" and spoken == ["ಸರಿನಾ?"]           # voice is Kannada only, no tag
    turn({"type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": "yes", "title": "ಹೌದು / Yes"}}})
    assert seen[-1] == "ಹೌದು / Yes"                            # a tapped button reaches the agent as text


def test_clean_buttons_only_for_one_yes_no_question():
    yes = wa.clean("ಸರಿನಾ?\n\nIn English: Is that okay?\n[YES_NO]")
    assert yes == ("ಸರಿನಾ?\n\nIn English: Is that okay?", True)
    assert not wa.clean("ದಿನಾಂಕ?\nIn English: What is the date of death?\n[YES_NO]")[1]          # open question
    assert not wa.clean("x\nIn English: Is there a will? Any dispute?\n[YES_NO]")[1]                  # two questions
    assert not wa.clean("x\nIn English: Is that okay?")[1]                                             # no tag
    text, b = wa.clean("ಸರಿ\nIn English:\nIn English: No Class I heirs.\n[NO_YES]")                  # seen live 12-19
    assert text == "ಸರಿ\nIn English: No Class I heirs." and not b


class FakeTranslate:
    def __init__(self):
        self.text = self

    def translate(self, input, source_language_code, target_language_code, model):
        return type("R", (), {"translated_text": "EN(" + input + ")" if target_language_code == "en-IN" else "ಕನ್ನಡ"})()


def test_bilingual_fills_the_missing_language():
    t = FakeTranslate()
    assert wa.bilingual(t, "ಸರಿ") == "ಸರಿ\n\nIn English: EN(ಸರಿ)"
    assert wa.bilingual(t, "ಸರಿನಾ?\n[YES_NO]") == "ಸರಿನಾ?\n\nIn English: EN(ಸರಿನಾ?)\n[YES_NO]"   # tag kept, not translated
    assert wa.bilingual(t, "Is that okay?") == "ಕನ್ನಡ\n\nIn English: Is that okay?"
    both = "ಸರಿ\n\nIn English: Okay"
    assert wa.bilingual(t, both) == both
    assert wa.bilingual(None, "ಸರಿ") == "ಸರಿ"                                                  # translate down: send as is
    assert wa.clean(wa.bilingual(t, "ಸರಿನಾ?\n[YES_NO]"))[1] is False   # EN(...) does not start with a yes/no word
