"""After the officer's visit: where is the transfer now? Three stages, from live public data.

  done         every living heir is now an owner on Bhoomi's RTC
  in_progress  e-Chawadi's mutation register shows a pending inheritance (ಪೌತಿ/ವಾರಸು) entry on this survey number
  other_transfer  a pending entry of another kind (sale, gift...): someone else is moving this land, warn the family
  not_started  neither yet (or the visit has not happened)

Run: python engine/tracker.py CASE.json      (a case file written by the agent or the operator app)
"""
import json
import sys

import agent_match
import bhoomi
import blockers

SAY = {"done": "ಹೊಸ ಆರ್‌ಟಿಸಿಯಲ್ಲಿ ಎಲ್ಲ ವಾರಸುದಾರರ ಹೆಸರು ಬಂದಿದೆ. ಪೌತಿ ಖಾತೆ ಪೂರ್ಣ.",
       "in_progress": "ಖಾತೆ ಬದಲಾವಣೆ ನಡೆಯುತ್ತಿದೆ (ಬಾಕಿ ಇದೆ). ಆಕ್ಷೇಪಣೆ ಅವಧಿ ಮುಗಿದ ನಂತರ ಹೊಸ ಆರ್‌ಟಿಸಿ ಬರುತ್ತದೆ.",
       "other_transfer": "ಎಚ್ಚರಿಕೆ: ಈ ಸರ್ವೆ ನಂಬರ್‌ನಲ್ಲಿ ಬೇರೆ ಖಾತೆ ಬದಲಾವಣೆ (ಕ್ರಯ/ದಾನ ಇತ್ಯಾದಿ) ಬಾಕಿ ಇದೆ. ತಕ್ಷಣ ತಹಸೀಲ್ದಾರ್ ಕಚೇರಿಯಲ್ಲಿ ವಿಚಾರಿಸಿ.",
       "not_started": "ಇನ್ನೂ ಅರ್ಜಿ ದಾಖಲಾಗಿಲ್ಲ. ಗ್ರಾಮ ಆಡಳಿತ ಅಧಿಕಾರಿ ಭೇಟಿ ಮತ್ತು OTP ಆದ ಮೇಲೆ ಇಲ್ಲಿ ಕಾಣುತ್ತದೆ."}


def stage(heir_names, owners, mutations, survey):
    """Pure decision, tested without the network."""
    missing = [n for n in heir_names if not agent_match.deceased_row(n, owners)]
    if heir_names and not missing:
        return "done", "all heirs are owners on the current RTC", []
    sn = blockers.base_survey(str(survey))
    pending = [m for m in mutations if sn in {blockers.base_survey(x) for x in m["surveys"]}]
    # ponytail: register label for inheritance not yet seen live (only sales so far); matched on ಪೌತಿ / ವಾರಸು
    ours = [m for m in pending if "ಪೌತಿ" in m["kind"] or "ವಾರಸ" in m["kind"]]
    if ours:
        return "in_progress", "; ".join(f"{m['kind']}: {m['status']}" for m in ours), missing
    if pending:
        return "other_transfer", "; ".join(f"{m['kind']}: {m['status']}" for m in pending), missing
    return "not_started", "no pending mutation on this survey number", missing


def track(case):
    """case: the agent/operator case dict (needs land codes and family). Live Bhoomi + e-Chawadi."""
    import papers
    L = case["land"]
    heirs = [h["name"] for h in papers.heirs_for(case)]
    f = bhoomi.open_survey(L["dist"], L["taluk"], L["hobli"], L["vlg"], L["survey"])
    _, hs = bhoomi.hissas(f)
    pick = next((v for v, label in hs if label == str(L.get("hissa"))), hs[0][0] if hs else None)
    owners = bhoomi.owners(f, pick)["owners"] if pick else []
    loc = {"dist": L["dist"], "taluk": L["taluk"], "hobli": L["hobli"], "village_code": f"{L['lgd']}_{L['vlg']}", "survey": L["survey"]}
    muts = blockers.parse_mutations(blockers._echawadi("GetActiveCasesofMutationStatus", loc))
    st, detail, missing = stage(heirs, owners, muts, L["survey"])
    return {"stage": st, "detail": detail, "heirs_not_on_rtc_yet": missing, "say_kn": SAY[st]}


if __name__ == "__main__":
    o = [{"name": "ಲಕ್ಷ್ಮಮ್ಮ"}, {"name": "ರವಿ ಬಿನ್ ಲೇ ರಾಮಪ್ಪ"}]
    m = [{"kind": "(ಅ) ಪೌತಿ", "status": "ಬಾಕಿಇದೆ", "surveys": ["16 / * / 1"]}]
    assert stage(["ಲಕ್ಷ್ಮಮ್ಮ", "ರವಿ"], o, [], "16")[0] == "done"
    assert stage(["ಲಕ್ಷ್ಮಮ್ಮ", "ರವಿ", "ಕಾವ್ಯ"], o, m, "16")[:2] == ("in_progress", "(ಅ) ಪೌತಿ: ಬಾಕಿಇದೆ")
    assert stage(["ಲಕ್ಷ್ಮಮ್ಮ", "ರವಿ", "ಕಾವ್ಯ"], o, m, "17")[0] == "not_started"   # other survey's mutation
    assert stage(["ಕಾವ್ಯ"], o, [], "16")[2] == ["ಕಾವ್ಯ"]                          # daughter missing is named
    sale = [{"kind": "(ಆ) ಕ್ರಯ", "status": "ಬಾಕಿಇದೆ", "surveys": ["16"]}]
    assert stage(["ಕಾವ್ಯ"], o, sale, "16")[0] == "other_transfer"                  # a sale is not their pouthi
    if len(sys.argv) > 1:
        print(json.dumps(track(json.load(open(sys.argv[1]))), ensure_ascii=False, indent=1))
    else:
        print("ok")
