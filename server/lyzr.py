"""General process questions ("what documents?", "how long?"): a Lyzr agent picks which vetted answer in kb/faq.json fits.

Families only ever see our own reviewed text, never generated words. Measured 2026-12-01: free generation slipped
(gpt-4o-mini wrote wrong Kannada; Sarvam translations turned "auto-mutation" into "auto-gene" and "hissa" into
"participation"), and a Lyzr gpt-4o checker missed some of those. Matching was 15/15 on colloquial, romanised,
off-topic and injection questions. Anything not clearly matched goes to the Nadakacheri.

Never used for a family's own heirs, shares or land: those come only from our code.
"""
import concurrent.futures
import json
import re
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


class ProcessHelper:
    def __init__(self, settings, run=None):
        self.ready = bool(settings.lyzr_api_key and settings.lyzr_agent_id)
        self.settings, self._run, self._agent = settings, run, None

    def _sdk_run(self, msg):
        if self._agent is None:
            from lyzr import Studio   # only needed when Lyzr is set up
            self._agent = Studio(api_key=self.settings.lyzr_api_key).get_agent(self.settings.lyzr_agent_id)
        # No session id: on 2026-12-01 some ids always failed with "Session not found"; each question stands alone.
        return self._agent.run(msg, user_id="pauti-mitra").response

    def ask(self, question, session_id=None) -> dict:
        if not self.ready:
            return FALLBACK
        try:
            reply = _POOL.submit(self._run or self._sdk_run, message(question)).result(timeout=TIMEOUT_S)
        except Exception:  # noqa: BLE001 - any failure: send them to the office, never guess
            return FALLBACK
        m = re.search(r'"id"\s*:\s*"([a-z0-9-]+)"', reply or "")
        f = BY_ID.get(m.group(1)) if m else None
        if f is None:
            return FALLBACK
        return {"id": f["id"], "answer": f["a_en"], "answer_kn": f["a_kn"], "question_kn": f["q_kn"],
                "source": SOURCE, "say_kn": f"{f['a_kn']} {NOTE_KN}"}
