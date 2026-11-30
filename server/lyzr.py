"""General process questions ("what documents?", "how long?") answered by a Lyzr agent over our vetted notes (kb/).

Lyzr answers in English (gpt-4o stays inside the notes); Sarvam's mayura model (formal) turns it into Kannada.
Measured 2026-12-01: gpt-4o-mini wrote wrong Kannada words, and sarvam-translate once invented an unrelated sentence,
so neither is used. A translation far shorter or longer than the English is treated as broken: we keep the English.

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


# Terms mayura got wrong on 2026-12-01 (ನಾড়ಕೇರಿ ખાતે; "ಆದಾಯ ನ್ಯಾಯಾಲಯ" = income court) go in already in Kannada.
# Longest first, so "revenue court case" wins over "revenue court".
GLOSSARY = sorted({
    "Pauti Mitra": "ಪೌತಿ ಮಿತ್ರ", "pouthi khata": "ಪೌತಿ ಖಾತೆ", "Nadakacheri": "ನಾಡಕಚೇರಿ", "Tahsildar": "ತಹಸೀಲ್ದಾರ್",
    "revenue court": "ಕಂದಾಯ ನ್ಯಾಯಾಲಯ", "revenue office": "ಕಂದಾಯ ಕಚೇರಿ", "Seva Sindhu": "ಸೇವಾ ಸಿಂಧು",
    "village officer": "ಗ್ರಾಮ ಆಡಳಿತ ಅಧಿಕಾರಿ", "Revenue Inspector": "ಕಂದಾಯ ನಿರೀಕ್ಷಕ", "Sub-Registrar": "ಉಪನೋಂದಣಾಧಿಕಾರಿ",
    "family tree certificate": "ವಂಶವೃಕ್ಷ ಪ್ರಮಾಣಪತ್ರ", "release deed": "ಬಿಡುಗಡೆ ಪತ್ರ", "partition deed": "ವಿಭಾಗ ಪತ್ರ",
    "RTC": "ಆರ್‌ಟಿಸಿ", "taluk office": "ತಾಲ್ಲೂಕು ಕಚೇರಿ", "e-Pouthi": "ಇ-ಪೌತಿ",
}.items(), key=lambda kv: -len(kv[0]))
# Any other Indian script (Devanagari to Malayalam, except Kannada) means the translation broke.
_OTHER_SCRIPT = re.compile(r"[\u0900-\u0C7F\u0D00-\u0D7F]")


def _pre(text):
    for en, kn in GLOSSARY:
        text = re.sub(re.escape(en), kn, text, flags=re.IGNORECASE)
    return text


def _mayura(text):
    import voice   # engine/voice.py: Sarvam client from SARVAM_API_KEY
    return voice.client().text.translate(input=text, source_language_code="en-IN", target_language_code="kn-IN",
                                         model="mayura:v1", mode="formal").translated_text


class ProcessHelper:
    def __init__(self, settings, run=None, translate=None):
        self.ready = bool(settings.lyzr_api_key and settings.lyzr_agent_id and settings.lyzr_kb_id)
        self.settings, self._run, self._translate, self._agent = settings, run, translate or _mayura, None

    def _kannada(self, english):
        try:
            kn = (self._translate(_pre(english)) or "").strip()
        except Exception:  # noqa: BLE001 - keep the English answer
            return None
        if not kn or _OTHER_SCRIPT.search(kn) or not 0.4 <= len(kn) / len(english) <= 3:
            return None
        return kn

    def _sdk_run(self, question, session_id):
        if self._agent is None:
            from lyzr import Studio   # only needed when Lyzr is set up
            studio = Studio(api_key=self.settings.lyzr_api_key)
            self._agent = (studio.get_agent(self.settings.lyzr_agent_id), studio.get_knowledge_base(self.settings.lyzr_kb_id))
        agent, kb = self._agent
        # Each question stands alone, so no Lyzr session: on 2026-12-01 some of our own session ids
        # ("dbg-1", "live-test-2") always failed with "Session not found" while others worked.
        return agent.run(question, user_id="pauti-mitra", knowledge_bases=[kb]).response

    def ask(self, question, session_id) -> dict:
        if not self.ready:
            return {"answer": None, "answer_kn": None, "source": None, "say_kn": FALLBACK_KN}
        run = self._run or self._sdk_run
        try:
            answer = _POOL.submit(run, _scrub(question), session_id).result(timeout=TIMEOUT_S)
        except Exception:  # noqa: BLE001 - any failure: send them to the office, never guess
            return {"answer": None, "answer_kn": None, "source": None, "say_kn": FALLBACK_KN}
        answer = (answer or "").strip()
        if not answer or answer.startswith("[Content blocked"):   # a guardrail stopped it: never show that text to a family
            return {"answer": None, "answer_kn": None, "source": None, "say_kn": FALLBACK_KN}
        kn = self._kannada(answer)
        return {"answer": answer, "answer_kn": kn, "source": SOURCE, "say_kn": f"{kn or answer} {NOTE_KN}"}
