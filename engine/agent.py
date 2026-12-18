"""Pauti Mitra agent: a Kannada conversation that ends in a filled pouthi preparation pack.

The LLM (sarvam-105b) asks one question at a time and calls tools. It never decides who inherits or what
blocks the transfer: compute_heirs (heirs.py) and check_blockers (blockers.py) do, from code and live data.

Run:  .venv313/bin/python engine/agent.py                 (chat in the terminal)
      .venv313/bin/python engine/agent.py --script FILE   (one user message per line; for demos and tests)
Needs SARVAM_API_KEY (.env) and PAUTI_DB (survey index).
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agent_match  # noqa: E402

for line in (HERE.parent / ".env").read_text().splitlines() if (HERE.parent / ".env").exists() else []:
    k, _, v = line.partition("=")
    os.environ.setdefault(k.strip(), v.strip())

DB = os.environ.get("PAUTI_DB", "data/karnataka_lands_full.db")
CASES = Path(os.environ.get("PAUTI_CASES", HERE.parent / "cases"))  # local only, gitignored: family data

SYSTEM = """You are Pauti Mitra, helping a rural Karnataka family move a dead person's land record (RTC) into the heirs' names (pouthi khata).
Speak simple, polite Kannada. Ask ONE short question at a time. The user may not read well: no lists of questions, no legal jargon.

First, in one short sentence: you will save the family's names and land details only to prepare their papers,
nothing is shared, and they can ask to delete it any time. Ask if that is okay. Call record_consent with their answer.
If they say no, do not save anything; just answer general questions. If they ever ask to delete, call forget_case.

Collect, in this order:
1. Who died (name, man or woman, date of death if known). Religion (the rules cover Hindu, Jain, Sikh, Buddhist).
2. Is there a will? Any family dispute or court case on the land? Is it ancestral (joint family) land?
3. Is the husband/wife alive? Is the dead person's mother alive (only matters if a man died)?
   If one is alive, ask their name and pass it to record_family (if the name is not known, use ತಾಯಿ or ಹೆಂಡತಿ/ಗಂಡ as the name). A living mother or spouse left out of record_family loses her share.
4. Every child: name, son or daughter, alive or dead. ALWAYS ask about daughters, including married daughters.
   For a child who died: their husband/wife if alive, and their children.
   Do NOT ask about husbands/wives or children of LIVING children: they do not inherit here. Do not ask for full names or surnames.
5. The land: village and survey number (hissa if they know it).
Speech transcripts write numbers as words (ಹದಿನಾರು = 16, ಒಂದು = 1): pass survey and hissa to tools as digits.
Whenever the user gives the village and survey number (or hissa), call find_land right away, even if family facts are still missing.
Call record_family as soon as you have family facts (call it again whenever facts change). Write names exactly as the
user says them, in Kannada script. Then call find_land, check_blockers, compute_heirs.

Rules:
- Never state heirs or shares yourself. Only explain what compute_heirs returns, and say each share it gives (it is the law, already worked out; do not say the office will decide shares unless it returned needs_review).
- If a tool returns an error (the government website is slow), say so simply and that you will try again; never guess the result. If it says NeedsReview, say the revenue office must decide.
- If an heir (often a daughter) wants to give up a share: her name still goes on the RTC first. Only later, and only if she herself
  chooses, she can give it up by a registered release deed at the Sub-Registrar. Record it in relinquish and explain this. Never pressure.
- Explain blockers in plain words with what to do.
- If find_land says deceased_on_rtc is false, stop and sort that out with the family before making papers.
- Everyone goes on the RTC together first; dividing the land is a separate later step. The family does not need to agree on division to start.
- When a tool result has "say_kn", say that text exactly as written. Do not change, shorten or add to facts, names, shares or statuses.
- Before make_papers: call read_back, say its say_kn, and wait. Call confirm_details only after they say yes. make_papers refuses until then.
- If find_land fails because the website is down, carry on with the family details; papers can be made with the land marked "not yet checked".
- If the family asks how their transfer is going (after the visit), call track_transfer and say its say_kn.
- If the family wants the village officer to visit, call request_visit. After make_papers, offer it once: ask if they want the village officer to visit.
  request_visit only works after the details are confirmed and the dead person is on the RTC; if it returns an error, explain it simply.
- For a general question about the process (documents, steps, how long, objections, a word they don't know), call ask_procedure and say its say_kn exactly, word for word (it is reviewed text). Never use it for this family's heirs, shares or land.
- When heirs and land are known, call make_papers and tell them what is in the pack (heirs, family tree drawing, affidavit draft, checklist, OTP-day list).
"""

PERSON = {"type": "object", "properties": {
    "name": {"type": "string"}, "sex": {"type": "string", "enum": ["M", "F"]}, "alive": {"type": "boolean"},
    "spouse": {"type": "string", "description": "living husband/wife of a child who died, else omit"},
    "children": {"type": "array", "items": {"type": "object", "properties": {
        "name": {"type": "string"}, "sex": {"type": "string", "enum": ["M", "F"]}, "alive": {"type": "boolean"},
        "spouse": {"type": "string"}, "children": {"type": "array", "items": {"type": "object"}}},
        "required": ["name", "sex", "alive"]}}},
    "required": ["name", "sex", "alive"]}

TOOLS = [
    {"type": "function", "function": {"name": "record_family", "description": "Save or update the family facts in the case file. Names in Kannada script as the user said them.",
     "parameters": {"type": "object", "properties": {
         "deceased_name": {"type": "string"}, "deceased_sex": {"type": "string", "enum": ["M", "F"]},
         "date_of_death": {"type": "string"},
         "religion": {"type": "string", "enum": ["hindu", "jain", "sikh", "buddhist", "muslim", "christian", "parsi", "other"]},
         "will": {"type": "boolean"}, "dispute": {"type": "boolean"}, "ancestral": {"type": "boolean"},
         "spouse_alive": {"type": "boolean", "description": "is the deceased's husband/wife alive? Always say, every call"},
         "spouse": {"type": "string", "description": "name of the living husband/wife; required when spouse_alive is true"},
         "mother_alive": {"type": "boolean", "description": "is the deceased's mother alive? Always say when a man died, every call"},
         "mother": {"type": "string", "description": "name of the deceased's living mother; required when mother_alive is true"},
         "children": {"type": "array", "items": PERSON}, "applicant": {"type": "string"},
         "relinquish": {"type": "array", "items": {"type": "string"}}},
         "required": ["deceased_name", "deceased_sex", "spouse_alive"]}}},
    {"type": "function", "function": {"name": "find_land", "description": "Find the land record and its current owners on Bhoomi.",
     "parameters": {"type": "object", "properties": {
         "village": {"type": "string", "description": "village name, Kannada or English"}, "survey": {"type": "string"},
         "hissa": {"type": "string", "description": "hissa number exactly as the family says it"},
         "place": {"type": "string", "description": "district or taluk, only when find_land returned need_place"}},
         "required": ["village", "survey"]}}},
    {"type": "function", "function": {"name": "check_blockers", "description": "Live check for court cases, transfers in progress, and e-Pouthi already filed on the found land.",
     "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "compute_heirs", "description": "Work out legal heirs and shares from the recorded family. The only source of heirs and shares.",
     "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "record_consent", "description": "Record whether the family agreed to their details being saved.",
     "parameters": {"type": "object", "properties": {"given": {"type": "boolean"}}, "required": ["given"]}}},
    {"type": "function", "function": {"name": "read_back", "description": "Get the exact read-back text (say_kn) to read to the family before papers.",
     "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "confirm_details", "description": "Call only after the family said the read-back names and land details are correct.",
     "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "forget_case", "description": "Delete everything saved for this family (case file and papers).",
     "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "track_transfer", "description": "After the officer's visit: where is the transfer now (not started, in progress, done, or someone else's transfer pending).",
     "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "request_visit", "description": "The family wants the village officer to visit: put this case on the officer's work-list.",
     "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "ask_procedure", "description": "General questions about the pouthi process: documents, steps, time, objections, what a term means. NOT for this family's heirs, shares or land.",
     "parameters": {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]}}},
    {"type": "function", "function": {"name": "make_papers", "description": "Make the PDF pack for the family.",
     "parameters": {"type": "object", "properties": {}}}},
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}


def owner_match(name, owners):
    """Is the deceased on the RTC? (see agent_match.deceased_row)"""
    return agent_match.deceased_row(name, owners) is not None


from server.say import CHECK_KN, STATUS_SAY, say_blockers, say_heirs  # noqa: E402,F401


class AgentTools:
    """The model's tools, each one a CaseService call: the server's gates apply to the agent too."""
    def __init__(self, service, case_id, actor):
        self.service, self.case_id, self.actor = service, case_id, actor
        self.usage = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}

    def _do(self, name, **a):
        return getattr(self.service, name)(self.actor, self.case_id, **a)

    def record_consent(self, given):
        return self._do("consent", given=given)

    def record_family(self, spouse_alive=None, mother_alive=None, **a):
        """Each call replaces the whole family, so the model must state the spouse (and a man's mother) every time:
        a living wife or mother silently left out would lose her share (seen in live tests, 12-19)."""
        if spouse_alive is None or (a.get("deceased_sex") == "M" and mother_alive is None):
            return {"error": "say spouse_alive (and mother_alive when a man died) in every record_family call; ask the family if unsure"}
        for alive, key, word in ((spouse_alive, "spouse", "ಹೆಂಡತಿ/ಗಂಡ"), (mother_alive, "mother", "ತಾಯಿ")):
            if alive and not (a.get(key) or "").strip():
                return {"error": f"{key}_alive is true: pass {key} (her/his name; if not known use {word})"}
            if alive is False and a.get(key):
                return {"error": f"{key}_alive is false but a {key} name was given: which is right? ask the family"}
        return self._do("record_family", draft_id=None, **a)

    def find_land(self, village, survey, hissa=None, place=None):
        return self._do("find_land", village=village, survey=survey, hissa=hissa, place=place)

    def check_blockers(self):
        return self._do("check_blockers")

    def compute_heirs(self):
        return self._do("compute_heirs")

    def read_back(self):
        return self._do("read_back")

    def confirm_details(self):
        return self._do("confirm")

    def make_papers(self):
        return self._do("make_papers")

    def track_transfer(self):
        return self._do("track")

    def forget_case(self):
        return self._do("forget")

    def request_visit(self):
        return self._do("request_visit")

    def ask_procedure(self, question):
        # general process knowledge only; the family's own heirs, shares and land never come from here
        return self.service.process_helper.ask(str(question))


def chat(tools, messages, client, log=print):
    """Run the model until it answers the user (resolving tool calls on the way)."""
    for _ in range(8):
        r = client.chat.completions(model="sarvam-105b", reasoning_effort="low", max_tokens=4000, tools=TOOLS, messages=messages)
        u = tools.usage
        u["calls"] += 1
        u["prompt_tokens"] += getattr(r.usage, "prompt_tokens", 0) or 0
        u["completion_tokens"] += getattr(r.usage, "completion_tokens", 0) or 0
        m = r.choices[0].message
        calls = m.tool_calls or []
        messages.append({"role": "assistant", "content": m.content or "",
                         **({"tool_calls": [{"id": t.id, "type": "function", "function": {"name": t.function.name, "arguments": t.function.arguments}}
                                            for t in calls]} if calls else {})})
        if not calls:
            return m.content
        for t in calls:
            args = json.loads(t.function.arguments or "{}")
            log(f"  [tool] {t.function.name} {json.dumps(args, ensure_ascii=False)[:200]}")
            fn = getattr(tools, t.function.name, None) if t.function.name in TOOL_NAMES else None
            try:
                res = fn(**args) if fn else {"error": f"no tool {t.function.name}"}
            except Exception as e:  # noqa: BLE001 - tell the model, keep the conversation going
                res = {"error": f"{type(e).__name__}: {e}"}
            log(f"  [result] {json.dumps(res, ensure_ascii=False, default=str)[:300]}")
            messages.append({"role": "tool", "tool_call_id": t.id, "content": json.dumps(res, ensure_ascii=False, default=str)})
    return "(too many tool steps)"


def cli_service():
    """CaseService for the terminal: local SQLite file, demo data when PAUTI_DEMO=1."""
    from cryptography.fernet import Fernet
    from server import db
    from server.adapters import build
    from server.cases import CaseService
    from server.config import load_settings
    os.environ.setdefault("PAUTI_SECRET", "cli-only")
    os.environ.setdefault("PAUTI_FERNET_KEY", Fernet.generate_key().decode())
    os.environ.setdefault("PAUTI_ADAPTERS", "demo" if os.environ.get("PAUTI_DEMO") else "public")
    os.environ.setdefault("SURVEY_DB", DB)
    os.environ.setdefault("PAUTI_FILES", str(CASES))
    s = load_settings()
    return CaseService(db.connect(os.environ.get("DATABASE_URL", "sqlite:///agent-cli.db")), build(s), s)


def main():
    from sarvamai import SarvamAI
    client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])
    svc = cli_service()
    tools = AgentTools(svc, svc.create("cli:terminal")["id"], "cli:terminal")
    messages = [{"role": "system", "content": SYSTEM}]
    script = Path(sys.argv[sys.argv.index("--script") + 1]).read_text().splitlines() if "--script" in sys.argv else None
    turns = iter(script) if script else None
    print("Pauti Mitra (case", tools.case_id, ")")
    while True:
        try:
            user = next(turns) if turns else input("\nನೀವು: ")
        except (StopIteration, EOFError):
            break
        if not user.strip():
            continue
        if turns:
            print(f"\nನೀವು: {user}")
        messages.append({"role": "user", "content": user})
        print("\nಪೌತಿ ಮಿತ್ರ:", chat(tools, messages, client))
    print("\nusage:", tools.usage)


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        assert owner_match("ರಾಮಪ್ಪ", [{"name": "ರಾಮಪ್ಪ ಬಿನ್ ಲೇ ಚನ್ನಪ್ಪ"}])
        assert owner_match("Ramappa", [{"name": "ರಾಮಪ್ಪ ಬಿನ್ ಚನ್ನಪ್ಪ"}])
        assert not owner_match("ರಾಮಪ್ಪ", [{"name": "J.ಕೇಶವ A.ಜಯರಾಮು"}])
        print("ok")
    else:
        main()
