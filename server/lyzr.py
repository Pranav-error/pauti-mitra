"""General process questions ("what documents?", "how long?"): a Lyzr agent picks which vetted answer in kb/faq.json fits.

Families only ever see our own reviewed text, never generated words. Measured 2026-12-01: free generation slipped
(gpt-4o-mini wrote wrong Kannada; Sarvam translations turned "auto-mutation" into "auto-gene" and "hissa" into
"participation"), and a Lyzr gpt-4o checker missed some of those. Matching was 15/15 on colloquial, romanised,
off-topic and injection questions. Anything not clearly matched goes to the Nadakacheri.

Never used for a family's own heirs, shares or land: those come only from our code.
"""
import concurrent.futures
import datetime
import hashlib
import json
import os
import re
import tempfile
import threading
from pathlib import Path

FAQ = json.loads((Path(__file__).resolve().parents[1] / "kb" / "faq.json").read_text())
BY_ID = {f["id"]: f for f in FAQ}
MENU = "\n".join(f"{f['id']}: {f['q_en']}" for f in FAQ)
SOURCE = "Pauti Mitra vetted answers (kb/faq.json), matched by a Lyzr agent"
NOTE_KN = "(ಇದು ಸಾಮಾನ್ಯ ಮಾಹಿತಿ, ಕಾನೂನು ಸಲಹೆ ಅಲ್ಲ. ಅಂತಿಮ ತೀರ್ಮಾನ ಕಂದಾಯ ಕಚೇರಿಯದು.)"
FALLBACK_KN = "ಈ ಪ್ರಶ್ನೆಗೆ ಈಗ ಉತ್ತರ ಸಿಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ನಾಡಕಚೇರಿ ಅಥವಾ ಗ್ರಾಮ ಆಡಳಿತ ಅಧಿಕಾರಿಯನ್ನು ಕೇಳಿ."
FALLBACK = {"id": None, "answer": None, "answer_kn": None, "question_kn": None, "source": None, "say_kn": FALLBACK_KN}
MAX_Q = 1000
TIMEOUT_S = 40
_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="lyzr")


def _scrub(q):
    """Long digit runs (phone, Aadhaar, account numbers) never leave our server."""
    return re.sub(r"\d[\d\s-]{5,}\d", "[number]", q)[:MAX_Q]


def message(question):
    """The menu goes with every question, so the agent can never answer from a stale list."""
    return f"VETTED QUESTIONS (id: question):\n{MENU}\n\nQUESTION: {_scrub(question)}"


def _suffix(filename):
    ext = Path(filename).suffix.lower()
    if ext == ".mp4":    # Safari's recording; Sarvam takes it as audio only when named .m4a
        return ".m4a"
    return ext if ext in (".webm", ".ogg", ".m4a", ".mp3", ".wav", ".aac") else ".webm"


def _sarvam_stt(audio, filename):
    import voice   # engine/voice.py: Sarvam saaras, Kannada
    with tempfile.NamedTemporaryFile(suffix=_suffix(filename)) as f:
        f.write(audio)
        f.flush()
        return voice.stt(voice.client(), f.name)


def _sarvam_tts(text):
    import voice   # Sarvam bulbul, the agent's voice
    with tempfile.TemporaryDirectory() as d:
        return Path(voice.tts(voice.client(), voice.speakable(text), os.path.join(d, "a.mp3"))).read_bytes()


class ProcessHelper:
    def __init__(self, settings, run=None, engine=None, stt=None, tts=None):
        self.ready = bool(settings.lyzr_api_key and settings.lyzr_agent_id)
        self.settings, self._run, self._agent, self.engine = settings, run, None, engine
        self._stt, self._tts = stt or _sarvam_stt, tts or _sarvam_tts
        self._lock, self._day, self._used = threading.Lock(), None, 0

    def _take(self):
        """ASK_DAILY_CAP paid calls a day (Lyzr and Sarvam), so a public demo cannot drain the credits.
        ponytail: in-memory, resets on restart; move to the db if several server processes run."""
        with self._lock:
            today = datetime.date.today()
            if self._day != today:
                self._day, self._used = today, 0
            self._used += 1
            return self._used <= self.settings.ask_daily_cap

    def _log_unanswered(self, question):
        if self.engine is not None:
            from server import db
            with self.engine.begin() as c:
                c.execute(db.unanswered.insert().values(question=_scrub(question)[:300]))

    def listen(self, audio, filename):
        """A spoken question to text (Kannada). Empty string when over the cap or nothing was heard."""
        if not self._take():
            return ""
        return (self._stt(audio, filename) or "").strip()

    def speech(self, key):
        """Spoken vetted answer (or the fallback) as mp3 bytes; made once per text, then served from disk."""
        f = BY_ID.get(key)
        if f is None and key != "fallback":
            return None
        text = f"{f['a_kn']} {NOTE_KN}" if f else FALLBACK_KN
        path = Path(self.settings.files_dir) / "ask-audio" / f"{key}-{hashlib.sha256(text.encode()).hexdigest()[:10]}.mp3"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".part")
            tmp.write_bytes(self._tts(text))
            tmp.replace(path)
        return path

    def _sdk_run(self, msg):
        if self._agent is None:
            from lyzr import Studio   # only needed when Lyzr is set up
            self._agent = Studio(api_key=self.settings.lyzr_api_key).get_agent(self.settings.lyzr_agent_id)
        # No session id: on 2026-12-01 some ids always failed with "Session not found"; each question stands alone.
        return self._agent.run(msg, user_id="pauti-mitra").response

    @staticmethod
    def answer_id(fid):
        """A tapped common question: our vetted answer, no Lyzr call, no cap used. None for an unknown id."""
        f = BY_ID.get(fid) if isinstance(fid, str) else None
        if f is None:
            return None
        return {"id": f["id"], "answer": f["a_en"], "answer_kn": f["a_kn"], "question_kn": f["q_kn"],
                "source": "Pauti Mitra vetted answers (kb/faq.json)", "say_kn": f"{f['a_kn']} {NOTE_KN}"}

    def ask(self, question, session_id=None) -> dict:
        if not self.ready or not self._take():
            return FALLBACK
        try:
            reply = _POOL.submit(self._run or self._sdk_run, message(question)).result(timeout=TIMEOUT_S)
        except Exception:  # noqa: BLE001 - any failure: send them to the office, never guess
            return FALLBACK
        m = re.search(r'"id"\s*:\s*"([a-z0-9-]+)"', reply or "")
        f = BY_ID.get(m.group(1)) if m else None
        if f is None:
            if m:   # Lyzr answered "none" (or an id we don't have): a question worth adding an answer for
                self._log_unanswered(question)
            return FALLBACK
        return {"id": f["id"], "answer": f["a_en"], "answer_kn": f["a_kn"], "question_kn": f["q_kn"],
                "source": SOURCE, "say_kn": f"{f['a_kn']} {NOTE_KN}"}
