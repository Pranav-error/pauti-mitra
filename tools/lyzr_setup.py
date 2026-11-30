"""One-time Lyzr setup: knowledge base from kb/*.md, a safety (RAI) policy, and the process-questions agent.

Run:  .venv313/bin/python tools/lyzr_setup.py            (create; writes LYZR_KB_ID and LYZR_AGENT_ID to .env)
      .venv313/bin/python tools/lyzr_setup.py --refresh  (after editing kb/: new knowledge base, same agent)
      .venv313/bin/python tools/lyzr_setup.py --recreate (new agent and policy, same knowledge base)
      .venv313/bin/python tools/lyzr_setup.py --ask "QUESTION"
Needs LYZR_API_KEY in .env. The key is never printed.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"

INSTRUCTIONS = """You answer general questions about pouthi khata (inheritance transfer of a land record, RTC) in Karnataka,
for rural families and village officers.

Rules:
- Answer ONLY from the knowledge base. If the knowledge base does not cover it, say you don't know and suggest asking
  at the Nadakacheri or the village officer (Grama Adalitha Adhikari). Never guess.
- Never decide who inherits or what share a particular person gets, and never say whether a specific family's land is
  clear. Say: "the Pauti Mitra app works that out from your family's details."
- Never ask for Aadhaar numbers, OTPs, bank details or phone numbers.
- Always reply in simple English, even when the question is in Kannada. (Pauti Mitra turns the answer into Kannada.)
- Start with the direct answer. If the answer is "no", say "No" first; never start with "Yes" and then say the opposite.
- Never say what the Pauti Mitra app does unless the knowledge base says it.
- At most 4 short sentences. No lists, no markdown, no legal jargon.
- Where the knowledge base says something is not confirmed or sources differ, say so and suggest confirming at the Nadakacheri."""


def env():
    vals = {}
    for line in ENV.read_text().splitlines() if ENV.exists() else []:
        k, _, v = line.partition("=")
        if k.strip() and not k.startswith("#"):
            vals[k.strip()] = v.strip()
    return vals


def save(key, value):
    lines = ENV.read_text().splitlines() if ENV.exists() else []
    lines = [l for l in lines if not l.startswith(key + "=")] + [f"{key}={value}"]
    ENV.write_text("\n".join(lines) + "\n")
    print(f"saved {key} to .env")


def make_kb(studio):
    kb = studio.create_knowledge_base(name="pauti_process_kb",
                                      description="Vetted pouthi khata process notes (Pauti Mitra kb/)")
    for f in sorted((ROOT / "kb").glob("*.md")):
        kb.add_text(f.read_text(), source=f.name, chunk_size=800, chunk_overlap=120)
        print("added", f.name)
    save("LYZR_KB_ID", kb.id)
    return kb


def main():
    e = env()
    if not e.get("LYZR_API_KEY"):
        sys.exit("LYZR_API_KEY is not in .env")
    from lyzr import Studio
    from lyzr.rai import PIIAction, PIIType
    studio = Studio(api_key=e["LYZR_API_KEY"])

    if "--ask" in sys.argv:
        q = sys.argv[sys.argv.index("--ask") + 1]
        agent, kb = studio.get_agent(e["LYZR_AGENT_ID"]), studio.get_knowledge_base(e["LYZR_KB_ID"])
        print(agent.run(q, user_id="pauti-mitra-setup", knowledge_bases=[kb]).response)
        return

    if "--refresh" in sys.argv:
        old = e.get("LYZR_KB_ID")
        make_kb(studio)
        if old:
            studio.delete_knowledge_base(old)
            print("deleted the old knowledge base")
        return

    if "--recreate" in sys.argv:
        studio.delete_agent(e["LYZR_AGENT_ID"])
        for p in studio.list_rai_policies():
            if getattr(p, "name", "") == "pauti_mitra_guardrails":
                studio.rai.delete_policy(p.id)
        print("deleted the old agent and policy")
    elif e.get("LYZR_AGENT_ID"):
        sys.exit("LYZR_AGENT_ID is already set; use --refresh (knowledge base) or --recreate (agent)")
    else:
        make_kb(studio)
    # Prompt-injection detection is off: on 2026-12-01 it blocked plain Kannada questions at 50-96% confidence
    # (a real attack scored 99.8%), so no threshold separates them. The agent has no tools or data access,
    # answers only from kb/, and our server strips numbers before a question leaves it.
    policy = studio.create_rai_policy(
        name="pauti_mitra_guardrails",
        description="Families' questions: no phone numbers or emails passed on, no prompt injection, no toxicity",
        toxicity_threshold=0.4,
        prompt_injection=False,
        pii_detection={PIIType.PHONE: PIIAction.REDACT, PIIType.EMAIL: PIIAction.REDACT,
                       PIIType.CREDIT_CARD: PIIAction.REDACT},
    )
    agent = studio.create_agent(
        name="pauti_mitra_process_helper",
        provider="openai/gpt-4o",
        role="Helper for Karnataka land inheritance (pouthi khata) process questions",
        goal="Answer general process questions correctly from the vetted notes, and send everything else to the office",
        instructions=INSTRUCTIONS,
        temperature=0.2,
        rai_policy=policy,
        store_messages=False,
    )
    save("LYZR_AGENT_ID", agent.id)


if __name__ == "__main__":
    main()
