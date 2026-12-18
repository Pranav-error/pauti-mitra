import json
from types import SimpleNamespace as NS

import pytest
import sqlalchemy as sa

import agent
from helpers import settings
from server import db
from server.adapters import build
from server.cases import CaseService

FAMILY = {"deceased_name": "ರಾಮಪ್ಪ", "deceased_sex": "M", "spouse_alive": True, "mother_alive": False, "spouse": "ಲಕ್ಷ್ಮಮ್ಮ",
          "children": [{"name": "ರವಿ", "sex": "M", "alive": True}]}


class FakeLLM:
    """Replays tool calls, one model turn each, then a final text answer."""
    def __init__(self, steps):
        self.steps, self.chat = list(steps), self
        self.seen = []

    def completions(self, **kw):
        self.seen.append(kw["messages"][-1])
        if self.steps:
            name, args = self.steps.pop(0)
            calls = [NS(id=f"t{len(self.steps)}", function=NS(name=name, arguments=json.dumps(args, ensure_ascii=False)))]
            msg = NS(content="", tool_calls=calls)
        else:
            msg = NS(content="ಸರಿ", tool_calls=None)
        return NS(choices=[NS(message=msg)], usage=NS(prompt_tokens=10, completion_tokens=2))


@pytest.fixture
def tools(tmp_path):
    s = settings(tmp_path)
    svc = CaseService(db.connect("sqlite://"), build(s), s)
    cid = svc.create("wa:abc")["id"]
    return agent.AgentTools(svc, cid, "wa:abc")


def test_agent_tool_names_match_tools_schema(tools):
    names = {t["function"]["name"] for t in agent.TOOLS}
    assert "request_visit" in names
    assert all(callable(getattr(tools, n, None)) for n in names)


def test_scripted_tool_sequence_reaches_papers(tools):
    steps = [("record_consent", {"given": True}), ("record_family", FAMILY),
             ("find_land", {"village": "ದೊಡ್ಡಮಸ್ಕಲ್", "survey": "16"}), ("compute_heirs", {}),
             ("read_back", {}), ("confirm_details", {}), ("make_papers", {})]
    llm = FakeLLM(steps)
    msgs = [{"role": "system", "content": agent.SYSTEM}, {"role": "user", "content": "ನಮಸ್ಕಾರ"}]
    for _ in range(4):   # chat() stops after 8 model calls; keep the conversation going
        agent.chat(tools, msgs, llm, log=lambda *a: None)
        msgs.append({"role": "user", "content": "ಹೌದು"})
    with tools.service.engine.connect() as c:
        assert c.execute(sa.select(sa.func.count()).select_from(db.documents)).scalar() == 1
    assert tools.usage["calls"] >= 8
    assert all("error" not in m.get("content", "") for m in msgs if m["role"] == "tool")


def test_gate_reaches_model_as_error(tools):
    out = tools.make_papers()
    assert "error" in out


def test_request_visit_creates_worklist_item(tools):
    tools.record_consent(given=True)
    tools.record_family(**FAMILY)
    tools.find_land(village="ದೊಡ್ಡಮಸ್ಕಲ್", survey="16")
    assert "error" in tools.request_visit()                 # not confirmed yet: no request
    tools.read_back()
    tools.confirm_details()
    assert tools.request_visit() == {"queued": True}
    with tools.service.engine.connect() as c:
        w = c.execute(sa.select(db.worklist_items)).mappings().one()
    assert w["source"] == "whatsapp" and w["case_id"] == tools.case_id


def test_request_visit_refused_when_dead_person_not_on_rtc(tools):
    tools.record_consent(given=True)
    tools.record_family(**FAMILY)
    tools.service.adapters.land.owner_names = ["ಬೇರೆ ಯಾರೋ (someone else)"]
    tools.find_land(village="ದೊಡ್ಡಮಸ್ಕಲ್", survey="16")
    tools.read_back()
    tools.confirm_details()
    assert "not on the RTC" in tools.request_visit()["error"]
    with tools.service.engine.connect() as c:
        assert c.execute(sa.select(sa.func.count()).select_from(db.worklist_items).where(db.worklist_items.c.source == "whatsapp")).scalar() == 0


def test_visit_requests_capped_per_village_per_day(tools, monkeypatch):
    from server import cases
    monkeypatch.setattr(cases, "VISITS_PER_VILLAGE_DAY", 0)
    tools.record_consent(given=True)
    tools.record_family(**FAMILY)
    tools.find_land(village="ದೊಡ್ಡಮಸ್ಕಲ್", survey="16")
    tools.read_back()
    tools.confirm_details()
    assert tools.request_visit()["queued"] is False


def test_demo_register_rejects_unknown_survey_and_wrong_owner(tools, monkeypatch):
    monkeypatch.setenv("PAUTI_DEMO_REGISTER", "1")
    tools.record_consent(given=True)
    tools.record_family(**FAMILY)
    assert tools.find_land(village="Kattegenahalli", survey="24/5")["found"] is False   # village not in the register
    assert tools.find_land(village="Doddamaskal", survey="24/5")["found"] is False      # survey not in the register
    assert tools.find_land(village="Doddamaskal", survey="16/9")["found"] is False      # wrong hissa
    assert tools.find_land(village="ದೊಡ್ಡಮಸಕಲ್ಲು", survey="16")["found"]                  # model's own spelling, seen live
    assert tools.find_land(village="Hosakote", survey="16")["found"] is False            # a different village
    ok = tools.find_land(village="ಹೊಸಹಳ್ಳಿ", survey="16")
    assert ok["found"] and ok["owners"][0]["name"].startswith("ರಾಮಪ್ಪ")
    assert tools.find_land(village="Doddamaskal", survey="23")["deceased_on_rtc"] is False   # land is Siddamma's


def test_record_family_must_state_spouse_and_mother(tools):
    tools.record_consent(given=True)
    base = {"deceased_name": "ಮಲ್ಲೇಶ್", "deceased_sex": "M", "children": [{"name": "ಕಿರಣ್", "sex": "M", "alive": True}]}
    assert "spouse_alive" in tools.record_family(**base)["error"]                                   # wife not mentioned
    assert "pass spouse" in tools.record_family(**base, spouse_alive=True, mother_alive=False)["error"]   # alive, no name
    assert "error" in tools.record_family(**base, spouse_alive=False, mother_alive=False, spouse="ಕಮಲಾ")
    assert tools.record_family(**base, spouse_alive=True, mother_alive=False, spouse="ಕಮಲಾ").get("saved")
    assert tools.service.case_view(tools.case_id)["spouse"] == "ಕಮಲಾ"
