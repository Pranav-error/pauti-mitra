"""General process questions ("what documents?", "how long?") answered by a Lyzr agent over our vetted notes (kb/).

Never used for a family's own heirs, shares or land: those come only from our code. If Lyzr is not set up, slow or
down, the answer is a plain "ask at the Nadakacheri", never a guess.
"""
import concurrent.futures
import re

SOURCE = "Pauti Mitra process notes (kb/), via a Lyzr knowledge-base agent"
NOTE_KN = "(ಇದು ಸಾಮಾನ್ಯ ಮಾಹಿತಿ, ಕಾನೂನು ಸಲಹೆ ಅಲ್ಲ. ಅಂತಿಮ ತೀರ್ಮಾನ ಕಂದಾಯ ಕಚೇರಿಯದು.)"
FALLBACK_KN = "ಈ ಪ್ರಶ್ನೆಗೆ ಈಗ ಉತ್ತರ ಸಿಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ನಾಡಕಚೇರಿ ಅಥವಾ ಗ್ರಾಮ ಆಡಳಿತ ಅಧಿಕಾರಿಯನ್ನು ಕೇಳಿ."
MAX_Q = 1000
TIMEOUT_S = 40
_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="lyzr")


def _scrub(q):
    """Long digit runs (phone, Aadhaar, account numbers) never leave our server."""
    return re.sub(r"\d[\d\s-]{5,}\d", "[number]", q)[:MAX_Q]


class ProcessHelper:
    def __init__(self, settings, run=None):
        self.ready = bool(settings.lyzr_api_key and settings.lyzr_agent_id and settings.lyzr_kb_id)
        self.settings, self._run, self._agent = settings, run, None

    def _sdk_run(self, question, session_id):
        if self._agent is None:
            from lyzr import Studio   # only needed when Lyzr is set up
            studio = Studio(api_key=self.settings.lyzr_api_key)
            self._agent = (studio.get_agent(self.settings.lyzr_agent_id), studio.get_knowledge_base(self.settings.lyzr_kb_id))
        agent, kb = self._agent
        return agent.run(question, session_id=session_id, user_id="pauti-mitra", knowledge_bases=[kb]).response

    def ask(self, question, session_id) -> dict:
        if not self.ready:
            return {"answer": None, "source": None, "say_kn": FALLBACK_KN}
        run = self._run or self._sdk_run
        try:
            answer = _POOL.submit(run, _scrub(question), session_id).result(timeout=TIMEOUT_S)
        except Exception:  # noqa: BLE001 - any failure: send them to the office, never guess
            return {"answer": None, "source": None, "say_kn": FALLBACK_KN}
        answer = (answer or "").strip()
        if not answer:
            return {"answer": None, "source": None, "say_kn": FALLBACK_KN}
        return {"answer": answer, "source": SOURCE, "say_kn": f"{answer} {NOTE_KN}"}
