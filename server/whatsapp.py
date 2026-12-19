"""WhatsApp channel (Meta Cloud API) on the main server: voice note or text in, Kannada text + speech out, then the PDF once.

Webhook: GET /webhook (Meta's verify handshake), POST /webhook (signature check, queue, 200 at once).
The phone number is kept only as a salted hash (lookup) and Fernet-encrypted (replies). Never in clear, never in a file name.
"""
import collections
import hashlib
import hmac
import json
import os
import re
import queue
import threading
import urllib.error
import urllib.request
import uuid

import sqlalchemy as sa
from cryptography.fernet import Fernet
from fastapi import Request, Response

import agent
import voice
from server import db
from server.cases import CaseNotFound

SORRY = "ಕ್ಷಮಿಸಿ, ತಾಂತ್ರಿಕ ತೊಂದರೆ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ಕಳುಹಿಸಿ. / Sorry, a technical problem. Please try again shortly."
WA_EXTRA = """

WhatsApp format (this channel only):
- Write the Kannada reply first. Then a blank line, then the same message in simple English, starting with "In English:".
  When a tool gives say_kn, say it exactly in Kannada, then translate it below "In English:".
- Ask one question per message. Ask will, dispute and ancestral land as three separate questions; wife and mother separately.
- Only when the message is ONE question whose only answers are yes or no, put the tag [YES_NO] on the very last line.
  Never use it when asking for a name, date, number, village, religion or list of people.
"""
EN = "In English:"
BUTTONS = {"buttons": [{"type": "reply", "reply": {"id": "yes", "title": "ಹೌದು / Yes"}},
                       {"type": "reply", "reply": {"id": "no", "title": "ಇಲ್ಲ / No"}}]}


YES_NO_START = ("is ", "are ", "do ", "does ", "did ", "was ", "were ", "has ", "have ", "can ", "shall ", "will ", "should ")


def clean(reply):
    """-> (text, show Yes/No buttons). The model's tag is only a hint: buttons also need one yes/no question in the English."""
    tagged = bool(re.search(r"\[\s*(YES_NO|NO_YES)\s*\]", reply))
    text = re.sub(r"\[\s*[A-Z]+(_[A-Z]+)+\s*\]", "", reply)
    text = re.sub(rf"({EN}\s*)+", EN + " ", text).strip()
    en = text.split(EN)[-1].strip().lower() if EN in text else ""
    return text, tagged and en.count("?") == 1 and en.startswith(YES_NO_START)


TAG = re.compile(r"\[\s*[A-Z]+(_[A-Z]+)+\s*\]")
KANNADA = re.compile("[\u0C80-\u0CFF]")


def bilingual(sarvam, reply):
    """The model sometimes sends one language only (mostly the fixed say_kn texts). Fill in the other with Sarvam translate,
    so every message has Kannada and English. If translation fails, send what we have."""
    tags = [m.group(0) for m in TAG.finditer(reply)]
    body = TAG.sub("", reply).strip()
    try:
        if EN not in body and KANNADA.search(body):
            en = sarvam.text.translate(input=body[:1900], source_language_code="kn-IN", target_language_code="en-IN",
                                       model="sarvam-translate:v1").translated_text
            body = f"{body}\n\n{EN} {en}"
        elif not KANNADA.search(body):
            en = body.split(EN)[-1].strip()
            kn = sarvam.text.translate(input=en[:1900], source_language_code="en-IN", target_language_code="kn-IN",
                                       model="sarvam-translate:v1").translated_text
            body = f"{kn}\n\n{EN} {en}"
    except Exception:  # noqa: BLE001 - a missing translation must not lose the reply
        pass
    return "\n".join([body, *tags])


def kannada_part(reply):
    """Voice notes speak only the Kannada; the English is for reading."""
    return reply.split(EN)[0].strip() or reply


ONLY = "ದಯವಿಟ್ಟು ಧ್ವನಿ ಸಂದೇಶ ಅಥವಾ ಪಠ್ಯ ಕಳುಹಿಸಿ.\n\nIn English: Please send a voice note or text."


class Graph:
    def __init__(self, token, phone_id, version=os.environ.get("WA_GRAPH", "v23.0")):
        self.token, self.phone_id, self.base = token, phone_id, f"https://graph.facebook.com/{version}"

    def _call(self, path, data=None, ctype="application/json"):
        req = urllib.request.Request(f"{self.base}/{path}", data=data, headers={
            "Authorization": f"Bearer {self.token}", **({"Content-Type": ctype} if data else {})})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())

    def download_media(self, media_id):
        req = urllib.request.Request(self._call(media_id)["url"], headers={"Authorization": f"Bearer {self.token}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()

    def upload_media(self, data, mime, filename):
        b = uuid.uuid4().hex
        body = (f"--{b}\r\nContent-Disposition: form-data; name=\"messaging_product\"\r\n\r\nwhatsapp\r\n"
                f"--{b}\r\nContent-Disposition: form-data; name=\"type\"\r\n\r\n{mime}\r\n"
                f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\nContent-Type: {mime}\r\n\r\n").encode()
        return self._call(f"{self.phone_id}/media", body + data + f"\r\n--{b}--\r\n".encode(), f"multipart/form-data; boundary={b}")["id"]

    def send(self, to, kind, payload):
        msg = {"messaging_product": "whatsapp", "to": to, "type": kind, kind: payload}
        return self._call(f"{self.phone_id}/messages", json.dumps(msg).encode())


class WhatsAppMessaging:
    """Messaging port over WhatsApp (used by the tracking job's alerts)."""
    def __init__(self, graph):
        self.g = graph

    def send_text(self, to, text):
        self.g.send(to, "text", {"body": text})

    def send_file(self, to, data, mime, filename):
        self.g.send(to, "document", {"id": self.g.upload_media(data, mime, filename), "filename": filename})


def sender_hash(settings, wa_id):
    return hashlib.sha256((settings.wa_app_secret + wa_id).encode()).hexdigest()[:16]


def phone_of(settings, enc):
    return Fernet(settings.fernet_key.encode()).decrypt(enc).decode()


def _conversation(service, settings, wa_id):
    """Find this sender's conversation, or start one with a new case. Returns (conv_id, case_id, messages, pack_sent)."""
    h = sender_hash(settings, wa_id)
    with service.engine.connect() as c:
        r = c.execute(sa.select(db.conversations).where(db.conversations.c.sender_hash == h)).mappings().first()
    if r and r["case_id"]:
        return r["id"], r["case_id"], list(r["messages"] or []), r["pack_sent"]
    cid = service.create(f"wa:{h}")["id"]
    msgs = [{"role": "system", "content": agent.SYSTEM + WA_EXTRA}]
    vals = dict(case_id=cid, messages=msgs, pack_sent=False, updated_at=db.now(),
                phone_enc=Fernet(settings.fernet_key.encode()).encrypt(wa_id.encode()))
    with service.engine.begin() as c:
        if r:
            c.execute(db.conversations.update().where(db.conversations.c.id == r["id"]).values(**vals))
            conv = r["id"]
        else:
            conv = c.execute(db.conversations.insert().values(sender_hash=h, channel="whatsapp", **vals)).inserted_primary_key[0]
    return conv, cid, msgs, False


def handle_message(service, settings, graph, wa_id, msg, sarvam, chat=agent.chat):
    kind = msg.get("type")
    if kind == "interactive":   # a tapped Yes/No button arrives as its title
        msg = {"type": "text", "text": {"body": (msg.get("interactive", {}).get("button_reply") or {}).get("title", "")}}
        kind = "text"
    if kind not in ("audio", "text"):
        return graph.send(wa_id, "text", {"body": ONLY})
    conv, cid, messages, pack_sent = _conversation(service, settings, wa_id)
    h = sender_hash(settings, wa_id)
    if kind == "audio":
        tmp = os.path.join(settings.files_dir, f"wa-{h}-{uuid.uuid4().hex[:6]}-in.ogg")
        with open(tmp, "wb") as f:
            f.write(graph.download_media(msg["audio"]["id"]))
        try:
            text = voice.stt(sarvam, tmp)
        finally:
            os.remove(tmp)
    else:
        text = msg["text"]["body"]
    messages.append({"role": "user", "content": text})
    tools = agent.AgentTools(service, cid, f"wa:{h}")
    reply = chat(tools, messages, sarvam, log=lambda *a: None)
    with service.engine.begin() as c:   # forget_case during the turn deletes the conversation: then nothing is saved back
        c.execute(db.conversations.update().where(db.conversations.c.id == conv).values(messages=messages, updated_at=db.now()))
    reply, yes_no = clean(bilingual(sarvam, reply))
    if yes_no and len(reply) <= 1024:   # Meta's limit for a button message body
        graph.send(wa_id, "interactive", {"type": "button", "body": {"text": reply}, "action": BUTTONS})
    else:
        graph.send(wa_id, "text", {"body": reply})
    if kind == "audio":
        out = os.path.join(settings.files_dir, f"wa-{h}-{uuid.uuid4().hex[:6]}-out.mp3")
        voice.tts(sarvam, voice.speakable(kannada_part(reply)), out)
        try:
            graph.send(wa_id, "audio", {"id": graph.upload_media(open(out, "rb").read(), "audio/mpeg", "reply.mp3")})
        finally:
            os.remove(out)
    if not pack_sent:
        try:
            pdf = service.pack_bytes(cid)
        except (FileNotFoundError, CaseNotFound):   # no pack yet, or the family asked to forget
            return
        graph.send(wa_id, "document", {"id": graph.upload_media(pdf, "application/pdf", "pauti-pack.pdf"), "filename": "ಪೌತಿ-ಪತ್ರ.pdf"})
        with service.engine.begin() as c:
            c.execute(db.conversations.update().where(db.conversations.c.id == conv).values(pack_sent=True))


def signature_ok(secret, body, header):
    want = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(want, header or "")


def incoming(payload):
    """Meta webhook JSON -> [(wa_id, message)]. Status updates (sent/delivered/read) carry no messages."""
    return [(m["from"], m) for e in payload.get("entry", []) for ch in e.get("changes", [])
            for m in ch.get("value", {}).get("messages", []) or []]


def mount(app, service, settings):
    jobs = queue.Queue()
    app.state.wa_jobs = jobs
    seen = collections.deque(maxlen=5000)   # ponytail: in memory; a restart forgets, Meta's retries stop within hours
    ready = all((settings.wa_token, settings.wa_phone_id, settings.wa_app_secret, settings.wa_verify))

    @app.get("/webhook")
    def verify(request: Request):
        q = request.query_params
        if ready and q.get("hub.mode") == "subscribe" and hmac.compare_digest(q.get("hub.verify_token", ""), settings.wa_verify):
            return Response(q.get("hub.challenge", ""), media_type="text/plain")
        return Response(status_code=403)

    @app.post("/webhook")
    async def receive(request: Request):
        body = await request.body()
        if not ready or not signature_ok(settings.wa_app_secret, body, request.headers.get("X-Hub-Signature-256")):
            return Response(status_code=403)
        try:
            for job in incoming(json.loads(body or b"{}")):
                mid = job[1].get("id")
                if mid and mid in seen:   # Meta can deliver the same message twice
                    continue
                if mid:
                    seen.append(mid)
                jobs.put(job)
        except (ValueError, KeyError, AttributeError):
            return Response(status_code=400)
        return Response(status_code=200)   # answer at once; Meta retries slow webhooks

    def worker():
        graph, sarvam = Graph(settings.wa_token, settings.wa_phone_id), voice.client()
        while True:
            wa_id, msg = jobs.get()
            try:
                handle_message(service, settings, graph, wa_id, msg, sarvam)
            except Exception as e:  # noqa: BLE001 - one bad message must not stop the worker
                detail = ""
                if isinstance(e, urllib.error.HTTPError):   # Meta's error body says why (expired token, bad number...); no message text in it
                    try:
                        detail = f" {e.code} {json.loads(e.read()).get('error', {}).get('message', '')[:200]}"
                    except Exception:  # noqa: BLE001
                        detail = f" {e.code}"
                print("whatsapp turn failed:", type(e).__name__ + detail, flush=True)
                try:
                    graph.send(wa_id, "text", {"body": SORRY})
                except Exception:  # noqa: BLE001
                    pass

    def start():
        threading.Thread(target=worker, daemon=True, name="whatsapp").start()
    return ready, start
