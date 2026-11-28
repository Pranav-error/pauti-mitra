"""WhatsApp channel without Meta or Sarvam: fake Graph API and fake agent; checks signature, routing, voice, PDF once."""
import hashlib
import hmac
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.update(WA_TOKEN="t", WA_PHONE_ID="p", WA_APP_SECRET="s3cret", WA_VERIFY="v", PAUTI_CASES=tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import whatsapp as wa  # noqa: E402

SENT = []
wa.send = lambda to, kind, payload: SENT.append((to, kind, payload))
wa.download_media = lambda mid: b"OggS-fake"
wa.upload_media = lambda data, mime, name: f"media-{mime}"
wa.voice.stt = lambda c, path: "ನಮಸ್ಕಾರ"
wa.voice.tts = lambda c, text, out: Path(out).write_bytes(b"ID3")


def fake_chat(case, messages, client, log=print):
    case.record_consent(True)
    if "papers" in messages[-1]["content"]:  # pretend the agent made the pack this turn
        (wa.agent.CASES / f"{case.d['id']}-pack.pdf").write_bytes(b"%PDF-1.4")
    return "ಸರಿ"


wa.agent.chat = fake_chat

# signature: wrong secret is rejected, right one accepted
body = b'{"entry": []}'
good = "sha256=" + hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
assert wa.signature_ok(body, good) and not wa.signature_ok(body, good[:-1] + "0") and not wa.signature_ok(body, None)

# parse: messages yes, delivery statuses no
hook = {"entry": [{"changes": [{"value": {"messages": [{"from": "919900000001", "type": "audio", "audio": {"id": "m1"}}]}},
                               {"value": {"statuses": [{"status": "read"}]}}]}]}
jobs = wa.incoming(hook)
assert jobs == [("919900000001", {"from": "919900000001", "type": "audio", "audio": {"id": "m1"}})], jobs

# voice note in -> text + audio reply
wa.turn(*jobs[0], sarvam=None)
assert [k for _, k, _ in SENT] == ["text", "audio"], SENT
# text asking for papers -> text + PDF, once
SENT.clear()
wa.turn("919900000001", {"type": "text", "text": {"body": "papers please"}}, sarvam=None)
assert [k for _, k, _ in SENT] == ["text", "document"], SENT
SENT.clear()
wa.turn("919900000001", {"type": "text", "text": {"body": "thanks"}}, sarvam=None)
assert [k for _, k, _ in SENT] == ["text"], SENT          # PDF not sent again

# privacy: case files named by hash, never the phone number
assert not any("919900000001" in p.name for p in wa.agent.CASES.iterdir()), list(wa.agent.CASES.iterdir())
# unsupported message type -> polite text, no crash
SENT.clear()
wa.turn("919900000002", {"type": "sticker"}, sarvam=None)
assert SENT and SENT[0][1] == "text"
# the real HTTP handler: Meta's verify handshake and signed POSTs
import threading, urllib.request, urllib.error  # noqa: E401,E402
srv = wa.ThreadingHTTPServer(("127.0.0.1", 0), wa.H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}/webhook"
assert urllib.request.urlopen(base + "?hub.mode=subscribe&hub.verify_token=v&hub.challenge=42").read() == b"42"
for bad in (base + "?hub.mode=subscribe&hub.verify_token=wrong&hub.challenge=42",):
    try:
        urllib.request.urlopen(bad); raise AssertionError("wrong verify token accepted")
    except urllib.error.HTTPError as e:
        assert e.code == 403
def post(sig):
    req = urllib.request.Request(base, body, {"X-Hub-Signature-256": sig})
    try:
        return urllib.request.urlopen(req).status
    except urllib.error.HTTPError as e:
        return e.code
assert post(good) == 200 and post("sha256=00") == 403
srv.shutdown()
print("ok")
