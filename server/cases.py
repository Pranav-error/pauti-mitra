"""CaseService: the one writer of case data. Gates live here, so the agent, the PWA and WhatsApp all obey them.

Every public method takes `actor` ("user:<id>" or "wa:<sender_hash>") and writes one audit_log row (no names in it).
Rule failures come back as {"error": "..."}; a missing case raises CaseNotFound.
"""
import difflib
import functools
import hashlib
import os
from pathlib import Path

import sqlalchemy as sa

import agent_match
import heirs as heirs_mod
import papers
import tracker
from server import db
from server.ports import Place
from server.say import say_blockers, say_heirs

PRE_VISIT = db.STAGES[:db.STAGES.index("visit_done")]
TRACKED = {"visit_done", "in_progress", "other_transfer"}
DOWN_KN = "ಸರ್ಕಾರಿ ವೆಬ್‌ಸೈಟ್ ಉತ್ತರಿಸುತ್ತಿಲ್ಲ. ನಂತರ ಮತ್ತೆ ನೋಡುತ್ತೇವೆ."


VISITS_PER_VILLAGE_DAY = 5   # ponytail: fixed cap; per-officer setting if villages differ a lot

class CaseNotFound(Exception):
    pass


def _audited(fn):
    @functools.wraps(fn)
    def run(self, actor, case_id=None, *a, **k):
        with self.engine.begin() as c:
            if case_id is not None:
                self._row(c, case_id)
            out = fn(self, c, actor, case_id, *a, **k) if case_id is not None else fn(self, c, actor, *a, **k)
            cid = case_id if case_id is not None else out.get("id")
            detail = out["error"] if isinstance(out, dict) and "error" in out else "ok"
            c.execute(db.audit_log.insert().values(actor=actor, case_id=cid, action=fn.__name__, detail=detail))
            return out
    return run


def _norm(p):
    return {"name": (p.get("name") or "").strip(), "sex": p.get("sex", "M"), "alive": bool(p.get("alive", True)),
            "spouse": p.get("spouse") or None, "children": [_norm(k) for k in p.get("children") or []]}


def _bad_person(p, depth=0):
    if not isinstance(p, dict) or not isinstance(p.get("name"), str) or not p["name"].strip():
        return "each child needs a name"
    if p.get("sex", "M") not in ("M", "F") or not isinstance(p.get("alive", True), bool):
        return "sex must be M or F, alive true or false"
    if p.get("spouse") is not None and not isinstance(p["spouse"], str):
        return "spouse must be a name"
    kids = p.get("children") or []
    if not isinstance(kids, list) or depth > 6:
        return "children must be a list"
    return next((e for e in (_bad_person(k, depth + 1) for k in kids) if e), None)


def _bad_family(deceased_name, deceased_sex, names, flags, children, relinquish):
    """Type checks at the trust boundary, so a malformed request is a clear 422, never a crash."""
    if not isinstance(deceased_name, str) or not deceased_name.strip():
        return "deceased_name must be a name"
    if deceased_sex not in ("M", "F"):
        return "deceased_sex must be M or F"
    if any(n is not None and not isinstance(n, str) for n in names):
        return "spouse, mother, applicant, date_of_death and religion must be text"
    if any(not isinstance(f, bool) for f in flags):
        return "will, dispute and ancestral must be true or false"
    if not isinstance(children, (list, tuple)) or not isinstance(relinquish, (list, tuple)) \
            or any(not isinstance(n, str) for n in relinquish):
        return "children and relinquish must be lists"
    return next((e for e in (_bad_person(k) for k in children) if e), None)


def _names(children):
    for k in children:
        yield k["name"]
        if k["spouse"]:
            yield k["spouse"]
        yield from _names(k["children"])


class CaseService:
    def __init__(self, engine, adapters, settings):
        self.engine, self.adapters, self.settings = engine, adapters, settings
        from server.lyzr import ProcessHelper
        self.process_helper = ProcessHelper(settings, engine=engine)
        Path(settings.files_dir).mkdir(parents=True, exist_ok=True)

    # ---------- reading ----------
    def _row(self, c, cid):
        r = c.execute(sa.select(db.cases).where(db.cases.c.id == cid)).mappings().first()
        if not r:
            raise CaseNotFound(cid)
        return r

    def _family(self, c, cid):
        rows = c.execute(sa.select(db.persons).where(db.persons.c.case_id == cid).order_by(db.persons.c.position)).mappings().all()
        by_parent = {}
        for r in rows:
            by_parent.setdefault(r["parent_id"], []).append(r)
        one = lambda rel: next((r for r in by_parent.get(None, []) if r["relation"] == rel), None)  # noqa: E731

        def tree(r):
            return {"name": r["name"], "sex": r["sex"], "alive": r["alive"], "spouse": r["spouse_name"],
                    "children": [tree(k) for k in by_parent.get(r["id"], [])]}
        dead = one("deceased")
        return dead, one("spouse"), one("mother"), [tree(r) for r in by_parent.get(None, []) if r["relation"] == "child"]

    def _land(self, c, cid):
        return c.execute(sa.select(db.land).where(db.land.c.case_id == cid)).mappings().first()

    def _view(self, c, cid):
        r = self._row(c, cid)
        dead, spouse, mother, children = self._family(c, cid)
        v = {"id": cid, "stage": r["stage"], "review_reason": r["review_reason"], "village_code": r["village_code"],
             "consent": r["consent_at"] is not None, "read_back": r["read_back_at"] is not None,
             "confirmed": r["confirmed_at"] is not None, "worklist_item_id": r["worklist_item_id"],
             "religion": r["religion"], "will": r["will"], "dispute": r["dispute"], "ancestral": r["ancestral"],
             "applicant": r["applicant"], "relinquish": r["relinquish"] or [],
             "spouse": spouse["name"] if spouse else None, "mother": mother["name"] if mother else None,
             "children": children, "land": {}, "blockers": []}
        if dead:
            v["deceased"] = {"name": dead["name"], "sex": dead["sex"], "date_of_death": r["date_of_death"]}
        L = self._land(c, cid)
        if L:
            owners = L["owners"] or []
            v["land"] = {"village": L["village"], "place": L["place_name"], "survey": L["survey"], "hissa": L["hissa"],
                         "owners": owners, "checked": L["checked_at"] is not None, "source": L["source"],
                         "deceased_on_rtc": (agent_match.deceased_row(dead["name"], owners) is not None)
                         if dead and L["checked_at"] else None}
        v["blockers"] = [dict(check=b["name"], status=b["status"], detail=b["detail"], action=b["action"], source=b["source"])
                         for b in c.execute(sa.select(db.checks).where(db.checks.c.case_id == cid, db.checks.c.kind == "blocker")).mappings()]
        v["tracking"] = [dict(status=t["status"], detail=t["detail"], at=t["fetched_at"].isoformat(timespec="seconds") + "Z")
                         for t in c.execute(sa.select(db.checks).where(db.checks.c.case_id == cid, db.checks.c.kind == "tracking")
                                            .order_by(db.checks.c.id)).mappings()]
        return v

    def case_view(self, case_id):
        with self.engine.connect() as c:
            return self._view(c, case_id)

    def _place(self, L):
        return Place(village=L["village"], dist=L["dist"], taluk=L["taluk"], hobli=L["hobli"], vlg=L["vlg"],
                     lgd=L["lgd"], place_name=L["place_name"] or "")

    def _restage(self, c, cid):
        """Before the visit the stage follows from the facts; after it, tracking owns the stage."""
        r = self._row(c, cid)
        if r["stage"] not in PRE_VISIT:
            return
        L = self._land(c, cid)
        has = lambda t, *w: c.execute(sa.select(sa.func.count()).select_from(t).where(t.c.case_id == cid, *w)).scalar()  # noqa: E731
        if r["consent_at"] is None:
            st = "new"
        elif not has(db.persons):
            st = "consented"
        elif r["confirmed_at"] and has(db.documents):
            st = "papers_ready"
        elif r["confirmed_at"]:
            st = "confirmed"
        elif not L:
            st = "family_recorded"
        elif L["checked_at"] is None:
            st = "land_unchecked"
        elif has(db.checks, db.checks.c.kind == "blocker"):
            st = "checked"
        else:
            st = "land_found"
        c.execute(db.cases.update().where(db.cases.c.id == cid).values(stage=st))

    def _set(self, c, cid, **vals):
        c.execute(db.cases.update().where(db.cases.c.id == cid).values(**vals))

    # ---------- actions ----------
    def _drop_pack(self, c, cid):
        """The family or land changed: the old PDF is wrong now. Delete it, and let WhatsApp send the new one."""
        for (path,) in c.execute(sa.select(db.documents.c.path).where(db.documents.c.case_id == cid)):
            Path(path).unlink(missing_ok=True)
        c.execute(db.documents.delete().where(db.documents.c.case_id == cid))
        c.execute(db.conversations.update().where(db.conversations.c.case_id == cid).values(pack_sent=False))

    @_audited
    def create(self, c, actor, worklist_item_id=None, village_code=None):
        if worklist_item_id is not None:
            w = c.execute(sa.select(db.worklist_items).where(db.worklist_items.c.id == worklist_item_id)).mappings().first()
            if w and w["case_id"]:
                return {"id": w["case_id"], "existing": True}
            village_code = w["village_code"] if w else village_code   # the item's village always wins
        cid = c.execute(db.cases.insert().values(stage="new", created_by=actor, worklist_item_id=worklist_item_id,
                                                 village_code=village_code)).inserted_primary_key[0]
        if worklist_item_id is not None:
            c.execute(db.worklist_items.update().where(db.worklist_items.c.id == worklist_item_id).values(case_id=cid, status="started"))
        return {"id": cid}

    @_audited
    def consent(self, c, actor, cid, given):
        c.execute(db.consents.insert().values(case_id=cid, given=bool(given), by=actor, channel=actor.split(":")[0]))
        self._set(c, cid, consent_at=db.now() if given else None)
        self._restage(c, cid)
        return {"saved": bool(given)}

    def _consented(self, c, cid):
        return self._row(c, cid)["consent_at"] is not None

    @_audited
    def record_family(self, c, actor, cid, *, draft_id=None, deceased_name, deceased_sex, date_of_death=None, religion="hindu",
                      will=False, dispute=False, ancestral=False, spouse=None, mother=None, applicant=None,
                      children=(), relinquish=()):
        if not self._consented(c, cid):
            return {"error": "no consent yet"}
        if draft_id and self._row(c, cid)["draft_id"] == draft_id:
            return {"saved": True, "duplicate": True}
        bad = _bad_family(deceased_name, deceased_sex, (spouse, mother, applicant, date_of_death, religion),
                          (will, dispute, ancestral), children or [], relinquish or [])
        if bad:
            return {"error": f"bad family data: {bad}"}
        spouse, mother = (spouse or "").strip() or None, (mother or "").strip() or None
        kids = [_norm(k) for k in children or []]
        seen = set()
        for n in [x for x in (spouse, mother) if x] + list(_names(kids)):
            if n in seen:
                return {"error": f"names must be unique: {n}"}
            seen.add(n)
        c.execute(db.persons.delete().where(db.persons.c.case_id == cid))
        self._drop_pack(c, cid)
        pos = iter(range(10**6))

        def add(relation, name, sex=None, alive=True, spouse_name=None, parent=None):
            return c.execute(db.persons.insert().values(case_id=cid, relation=relation, name=name, sex=sex, alive=alive,
                                                        spouse_name=spouse_name, parent_id=parent, position=next(pos))).inserted_primary_key[0]
        add("deceased", deceased_name.strip(), deceased_sex, alive=False)
        if spouse:
            add("spouse", spouse, "F" if deceased_sex == "M" else "M")
        if mother:
            add("mother", mother, "F")

        def walk(k, parent=None):
            pid = add("child", k["name"], k["sex"], k["alive"], k["spouse"], parent)
            for g in k["children"]:
                walk(g, pid)
        for k in kids:
            walk(k)
        self._set(c, cid, draft_id=draft_id, date_of_death=date_of_death, religion=religion or "hindu", will=bool(will),
                  dispute=bool(dispute), ancestral=bool(ancestral), applicant=applicant, relinquish=list(relinquish or []),
                  read_back_at=None, confirmed_at=None, confirmed_by=None, review_reason=None)
        self._restage(c, cid)
        return {"saved": True, "children": len(kids)}

    @_audited
    def find_land(self, c, actor, cid, village, survey, hissa=None, place=None):
        if not self._consented(c, cid):
            return {"error": "no consent yet"}
        if not isinstance(village, str) or not isinstance(survey, (str, int)) \
                or any(x is not None and not isinstance(x, (str, int)) for x in (hissa, place)):
            return {"error": "bad land data: village, survey, hissa and place must be text"}
        survey, hissa = str(survey).strip(), (str(hissa).strip() if hissa else None)
        cands = self.adapters.survey_index.locate(village, survey)
        if not cands:
            return {"found": False, "say": "village + survey number not found; ask to repeat the village name or survey number"}
        if len(cands) > 1 and place:
            pick = difflib.get_close_matches(place.lower(), [p.place_name.lower() for p in cands], n=1, cutoff=0.3)
            cands = [p for p in cands if pick and p.place_name.lower() == pick[0]] or cands
        if len(cands) > 1:
            return {"found": False, "need_place": [p.place_name for p in cands],
                    "say": "several villages have this name; ask which district/taluk, then call again with place"}
        p = cands[0]
        dead, *_ = self._family(c, cid)
        r = self.adapters.land.lookup(p, survey, hissa, hint_owner=dead["name"] if dead else None)
        if r.need_hissa:   # a question back, not an answer: keep whatever land was found before
            return {"found": False, "village": p.village, "need_hissa": r.need_hissa,
                    "say": "ask which hissa, then call find_land again with hissa"}
        if not r.found and not r.website_down:
            return {"found": False, "say": "Bhoomi has no RTC for this survey number"}
        self._drop_pack(c, cid)
        c.execute(db.land.delete().where(db.land.c.case_id == cid))
        c.execute(db.checks.delete().where(db.checks.c.case_id == cid, db.checks.c.kind == "blocker"))
        base = dict(case_id=cid, village=p.village, place_name=p.place_name, dist=p.dist, taluk=p.taluk, hobli=p.hobli,
                    vlg=p.vlg, lgd=p.lgd, survey=survey)
        if r.website_down:
            c.execute(db.land.insert().values(**base, hissa=hissa, owners=[], source="unchecked"))
            out = {"found": False, "website_down": True,
                   "say": "Bhoomi is not answering. Carry on; the land will be marked 'not yet checked' and can be checked later."}
        else:
            c.execute(db.land.insert().values(**base, hissa=r.hissa, owners=r.owners, info=r.info, checked_at=db.now(),
                                              source=r.info.get("source", "Bhoomi")))
            on_rtc = agent_match.deceased_row(dead["name"], r.owners) is not None if dead else None
            c.execute(db.land.update().where(db.land.c.case_id == cid).values(deceased_on_rtc=on_rtc))
            if self._row(c, cid)["village_code"] is None:   # set once: a later lookup never moves a case out of an officer's scope
                self._set(c, cid, village_code=p.code)
            out = {"found": True, "village": p.village, "place": p.place_name, "survey": survey, "hissa": r.hissa,
                   "owners": r.owners, "ongoing_mutation": r.info.get("ongoing_mutation"), "deceased_on_rtc": on_rtc}
            if on_rtc is False:
                out["say"] = ("the person who died is NOT among the RTC owners. Pouthi needs them on the RTC. Read out the owner "
                              "names and ask: wrong survey/hissa, a different spelling, or was the land never moved into their name "
                              "(then the older pouthi must be done first)")
        self._set(c, cid, read_back_at=None, confirmed_at=None)   # the land is part of what the family confirms
        self._restage(c, cid)
        return out

    @_audited
    def check_blockers(self, c, actor, cid):
        L = self._land(c, cid)
        if not L or L["checked_at"] is None:
            return {"error": "find_land first"}
        try:
            bs = self.adapters.revenue.blockers(self._place(L), L["survey"])
        except (OSError, RuntimeError):
            return {"error": "website down", "say_kn": DOWN_KN}
        c.execute(db.checks.delete().where(db.checks.c.case_id == cid, db.checks.c.kind == "blocker"))
        for b in bs:
            c.execute(db.checks.insert().values(case_id=cid, kind="blocker", name=b["check"], status=b["status"],
                                                detail=b.get("detail"), action=b.get("action"), source=b.get("source")))
        self._restage(c, cid)
        return {"blockers": bs, "say_kn": say_blockers(bs)}

    @_audited
    def compute_heirs(self, c, actor, cid):
        v = self._view(c, cid)
        if "deceased" not in v:
            return {"error": "record_family first"}
        c.execute(db.heir_results.delete().where(db.heir_results.c.case_id == cid))
        try:
            hs = papers.heirs_for(v)
        except heirs_mod.NeedsReview as e:
            c.execute(db.heir_results.insert().values(case_id=cid, rules_version=heirs_mod.RULES_VERSION, needs_review_reason=str(e)))
            self._set(c, cid, review_reason=str(e), rules_version=heirs_mod.RULES_VERSION)
            return {"needs_review": str(e), "say": "the revenue office must decide this case"}
        out = [{"name": h["name"], "relation": h["relation"], "share": str(h["share"]),
                "percent": round(float(h["share"]) * 100, 1)} for h in hs]
        c.execute(db.heir_results.insert().values(case_id=cid, rules_version=heirs_mod.RULES_VERSION, json=out))
        self._set(c, cid, review_reason=None, rules_version=heirs_mod.RULES_VERSION)
        return {"heirs": out, "say_kn": say_heirs(hs, v["relinquish"])}

    @_audited
    def read_back(self, c, actor, cid):
        v = self._view(c, cid)
        if "deceased" not in v:
            return {"error": "record_family first"}
        try:
            heirs_txt = say_heirs(papers.heirs_for(v), v["relinquish"])
        except heirs_mod.NeedsReview:
            heirs_txt = "ವಾರಸುದಾರರನ್ನು ಕಂದಾಯ ಕಚೇರಿ ತೀರ್ಮಾನಿಸುತ್ತದೆ."
        L = v["land"]
        self._set(c, cid, read_back_at=db.now())
        return {"say_kn": f"ಒಮ್ಮೆ ಪರಿಶೀಲಿಸಿ. ತೀರಿಕೊಂಡವರು: {v['deceased']['name']}. {heirs_txt} ಜಮೀನು: {L.get('village', '?')} ಗ್ರಾಮ, "
                          f"ಸರ್ವೆ ನಂಬರ್ {L.get('survey', '?')}, ಹಿಸ್ಸಾ {L.get('hissa') or '?'}. ಇದು ಸರಿಯೇ?"}

    @_audited
    def confirm(self, c, actor, cid):
        if self._row(c, cid)["read_back_at"] is None:
            return {"error": "read back first"}
        self._set(c, cid, confirmed_at=db.now(), confirmed_by=actor)
        self._restage(c, cid)
        return {"confirmed": True}

    def _pdf_path(self, cid):
        return os.path.join(self.settings.files_dir, f"case-{cid}-pack.pdf")

    @_audited
    def make_papers(self, c, actor, cid):
        v = self._view(c, cid)
        if "deceased" not in v:
            return {"error": "record_family first"}
        if not v["confirmed"]:
            return {"error": "confirm first"}
        path = self._pdf_path(cid)
        papers.write(v, path)
        sha = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        c.execute(db.documents.delete().where(db.documents.c.case_id == cid))
        doc = c.execute(db.documents.insert().values(case_id=cid, kind="pack", path=path, sha256=sha)).inserted_primary_key[0]
        self._restage(c, cid)
        return {"document_id": doc}

    @_audited
    def mark_visit_done(self, c, actor, cid):
        if self._row(c, cid)["stage"] != "papers_ready":
            return {"error": "papers first"}
        self._set(c, cid, stage="visit_done", visit_done_at=db.now())
        return {"stage": "visit_done"}

    @_audited
    def track(self, c, actor, cid):
        r, L = self._row(c, cid), self._land(c, cid)

        def unknown(detail):   # always mark the attempt, so one stuck case can't hog the daily batch
            c.execute(db.checks.insert().values(case_id=cid, kind="tracking", status="unknown", detail=detail))
            self._set(c, cid, last_tracked_at=db.now())
        if not L:
            unknown("no land")
            return {"error": "find_land first"}
        v = self._view(c, cid)
        try:
            heir_names = [h["name"] for h in papers.heirs_for(v)]
            land = self.adapters.land.lookup(self._place(L), L["survey"], L["hissa"])
            if land.website_down or not land.found:
                raise OSError("Bhoomi down or no record")
            muts = self.adapters.revenue.mutations(self._place(L), L["survey"])
        except heirs_mod.NeedsReview:
            unknown("needs review")
            return {"error": "the revenue office decides heirs for this case"}
        except (OSError, RuntimeError) as e:
            unknown(type(e).__name__)
            return {"stage": "unknown", "changed": False, "say_kn": DOWN_KN}
        if L["checked_at"] is None:   # the land was never checked (portal was down at the visit): it is now
            c.execute(db.land.update().where(db.land.c.case_id == cid).values(
                owners=land.owners, info=land.info, hissa=land.hissa, checked_at=db.now(), source=land.info.get("source", "Bhoomi")))
        st, detail, missing = tracker.stage(heir_names, land.owners, muts, L["survey"])
        c.execute(db.checks.insert().values(case_id=cid, kind="tracking", status=st, detail=detail))
        before, after = r["stage"], r["stage"]
        if before in TRACKED and st != "not_started":
            after = st
        vals = {"last_tracked_at": db.now(), "stage": after}
        if after == "done":
            vals["done_at"] = db.now()
        self._set(c, cid, **vals)
        return {"stage": st, "case_stage": after, "changed": after != before, "previous": before,
                "heirs_not_on_rtc_yet": missing, "detail": detail, "say_kn": tracker.SAY[st]}

    @_audited
    def request_visit(self, c, actor, cid):
        L = self._land(c, cid)
        if not L:
            return {"error": "find_land first"}
        r = self._row(c, cid)
        if r["confirmed_at"] is None:      # misuse guard: only a family that went through the read-back and said yes
            return {"error": "read_back and confirm_details first"}
        if L["deceased_on_rtc"] is False:  # misuse guard: the dead person must be an owner (None = Bhoomi was down, not checked)
            return {"error": "the person who died is not on the RTC owners for this land; no visit request"}
        if r["worklist_item_id"] is None:
            village = r["village_code"] or f"{L['lgd']}_{L['vlg']}"
            today = db.now().replace(hour=0, minute=0, second=0, microsecond=0)
            w = db.worklist_items
            if c.execute(sa.select(sa.func.count()).select_from(w).where(
                    w.c.source == "whatsapp", w.c.village_code == village, w.c.created_at >= today)).scalar() >= VISITS_PER_VILLAGE_DAY:
                return {"queued": False, "say": "Many visit requests from this village today. Ask the family to send the request again tomorrow."}
            dead, *_ = self._family(c, cid)
            wid = c.execute(db.worklist_items.insert().values(
                village_code=village, survey=L["survey"], hissa=L["hissa"],
                owner_name=dead["name"] if dead else None, source="whatsapp", status="started", case_id=cid,
                note="Family asked for a visit on WhatsApp: details confirmed, name matches the RTC")).inserted_primary_key[0]
            self._set(c, cid, worklist_item_id=wid)
        return {"queued": True}

    @_audited
    def forget(self, c, actor, cid):
        for (path,) in c.execute(sa.select(db.documents.c.path).where(db.documents.c.case_id == cid)):
            Path(path).unlink(missing_ok=True)
        c.execute(db.conversations.delete().where(db.conversations.c.case_id == cid))   # chat history holds names
        w = db.worklist_items   # WhatsApp items hold the family's words: delete; officer items go back to open
        c.execute(w.delete().where(w.c.case_id == cid, w.c.source == "whatsapp"))
        c.execute(w.update().where(w.c.case_id == cid).values(case_id=None, status="open", note=None))
        c.execute(db.cases.delete().where(db.cases.c.id == cid))
        return {"deleted": True}

    def pack_bytes(self, case_id):
        with self.engine.connect() as c:
            self._row(c, case_id)
            p = c.execute(sa.select(db.documents.c.path).where(db.documents.c.case_id == case_id)).scalar()
        if not p or not os.path.exists(p):
            raise FileNotFoundError("no pack yet")
        return Path(p).read_bytes()
