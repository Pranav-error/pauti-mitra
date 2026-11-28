"""WhatsApp channel (Meta Cloud API): a family sends text or a voice note, gets a spoken Kannada reply, then the PDF pack.

Needs in .env (never committed): WA_TOKEN, WA_PHONE_ID, WA_APP_SECRET, WA_VERIFY. Optional: WA_GRAPH (default v23.0).
Run:  python app/whatsapp.py    -> webhook at http://127.0.0.1:8766/webhook (expose with a tunnel, register in Meta)

Flow per incoming message: check Meta's signature -> answer 200 at once -> in a worker thread:
voice note: download -> Sarvam speech to text -> agent turn -> reply as text + spoken mp3; papers made -> send the PDF.
"""
import hashlib
import hmac
import json
import os
import queue
import sys
import threading
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "engine"))
import agent  # noqa: E402  (loads .env)
import voice  # noqa: E402

GRAPH = f"https://graph.facebook.com/{os.environ.get('WA_GRAPH', 'v23.0')}"
CHATS = {}   # sender hash -> (Case, messages)  # ponytail: in memory; restart forgets chats (case files stay)
JOBS = queue.Queue()


def env(k):
    v = os.environ.get(k)
    if not v:
        raise RuntimeError(f"{k} missing in .env")
    return v


# ---------- Meta Graph API ----------
def graph(path, data=None, ctype="application/json"):
    req = urllib.request.Request(f"{GRAPH}/{path}", data=data, headers={"Authorization": f"Bearer {env('WA_TOKEN')}",
                                                                          **({"Content-Type": ctype} if data else {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def download_media(media_id):
    url = graph(media_id)["url"]
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {env('WA_TOKEN')}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def upload_media(data, mime, filename):
    b = uuid.uuid4().hex
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"messaging_product\"\r\n\r\nwhatsapp\r\n"
            f"--{b}\r\nContent-Disposition: form-data; name=\"type\"\r\n\r\n{mime}\r\n"
            f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\nContent-Type: {mime}\r\n\r\n").encode()
    body += data + f"\r\n--{b}--\r\n".encode()
    return graph(f"{env('WA_PHONE_ID')}/media", body, f"multipart/form-data; boundary={b}")["id"]


def send(to, kind, payload):
    msg = {"messaging_product": "whatsapp", "to": to, "type": kind, kind: payload}
    return graph(f"{env('WA_PHONE_ID')}/messages", json.dumps(msg).encode())


# ---------- one turn ----------
def sender_key(wa_id):
    """Case files are named by a hash, never the phone number."""
    return hashlib.sha256((env("WA_APP_SECRET") + wa_id).encode()).hexdigest()[:16]


def turn(wa_id, msg, sarvam):
    key = sender_key(wa_id)
    case, messages = CHATS.setdefault(key, (agent.Case(f"wa-{key}"), [{"role": "system", "content": agent.SYSTEM}]))
    if msg.get("type") == "audio":
        tmp = agent.CASES / f"wa-{key}-in.ogg"
        agent.CASES.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(download_media(msg["audio"]["id"]))
        try:
            text = voice.stt(sarvam, str(tmp))
        finally:
            tmp.unlink(missing_ok=True)
        spoken = True
    elif msg.get("type") == "text":
        text, spoken = msg["text"]["body"], False
    else:
        return send(wa_id, "text", {"body": "ದಯವಿಟ್ಟು ಧ್ವನಿ ಸಂದೇಶ ಅಥವಾ ಪಠ್ಯ ಕಳುಹಿಸಿ. / Please send a voice note or text."})
    had_pdf = case.d.get("papers_sent")
    messages.append({"role": "user", "content": text})
    reply = agent.chat(case, messages, sarvam, log=lambda *a: None)
    send(wa_id, "text", {"body": reply})
    if spoken:  # answer a voice note with voice too
        out = agent.CASES / f"wa-{key}-out.mp3"
        voice.tts(sarvam, voice.speakable(reply), str(out))
        try:
            send(wa_id, "audio", {"id": upload_media(out.read_bytes(), "audio/mpeg", "reply.mp3")})
        finally:
            out.unlink(missing_ok=True)
    pdf = agent.CASES / f"{case.d['id']}-pack.pdf"
    if pdf.exists() and not had_pdf:
        send(wa_id, "document", {"id": upload_media(pdf.read_bytes(), "application/pdf", "pauti-pack.pdf"),
                                 "filename": "ಪೌತಿ-ಪತ್ರ.pdf"})
        case.d["papers_sent"] = True
        case.save()


def worker():
    sarvam = voice.client()
    while True:
        wa_id, msg = JOBS.get()
        try:
            turn(wa_id, msg, sarvam)
        except Exception as e:  # noqa: BLE001 - one bad message must not stop the worker
            print("turn failed:", type(e).__name__, e, flush=True)
            try:
                send(wa_id, "text", {"body": "ಕ್ಷಮಿಸಿ, ತಾಂತ್ರಿಕ ತೊಂದರೆ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ಕಳುಹಿಸಿ. / Sorry, a technical problem. Please try again shortly."})
            except Exception:  # noqa: BLE001
                pass


# ---------- webhook ----------
def signature_ok(body, header):
    want = "sha256=" + hmac.new(env("WA_APP_SECRET").encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(want, header or "")


def incoming(payload):
    """Meta webhook JSON -> [(wa_id, message)]. Status updates (sent/delivered/read) carry no messages."""
    out = []
    for e in payload.get("entry", []):
        for ch in e.get("changes", []):
            for m in ch.get("value", {}).get("messages", []) or []:
                out.append((m["from"], m))
    return out


class H(BaseHTTPRequestHandler):
    def _send(self, code, body=b""):
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # Meta's one-time verification when the webhook is registered
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if q.get("hub.mode") == ["subscribe"] and q.get("hub.verify_token") == [env("WA_VERIFY")]:
            return self._send(200, q.get("hub.challenge", [""])[0].encode())
        self._send(403)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if not signature_ok(body, self.headers.get("X-Hub-Signature-256")):
            return self._send(403)
        for job in incoming(json.loads(body or b"{}")):
            JOBS.put(job)
        self._send(200)  # answer at once; Meta retries slow webhooks

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    for k in ("WA_TOKEN", "WA_PHONE_ID", "WA_APP_SECRET", "WA_VERIFY", "SARVAM_API_KEY"):
        env(k)
    threading.Thread(target=worker, daemon=True).start()
    port = int(os.environ.get("WA_PORT", 8766))
    print(f"WhatsApp webhook on http://127.0.0.1:{port}/webhook")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
