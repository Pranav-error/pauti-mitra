"""Heir rules engine: who inherits an owner's land, and what share (Hindu Succession Act; Indian Succession Act for Christians).

Code decides, the LLM only explains. Covers the common case (Hindu Succession Act 1956, as amended 2005):
  - male owner, no will: Class I heirs, s.8 + s.10 Rules 1-4
  - female owner, no will: s.15(1)(a) + s.16 Rule 2
Everything else raises NeedsReview and goes to the revenue office. The agent never guesses.

Text checked against the Indian Kanoon copy of the Act (doc/685111), not the gazette. Re-verify before the finale.

Case shape (what the agent fills in from the conversation):
  {"sex": "M"|"F", "religion": "hindu", "will": False, "ancestral": False, "dispute": False,
   "spouse": "name or None", "mother": "name or None",
   "children": [person]}
  person = {"name", "sex", "alive", "spouse": name or None, "children": [person]}
"""
from fractions import Fraction

RULES_VERSION = "hsa1956-2005+isa1925.v1"   # stored with every result; bump when a rule changes
# The Act covers Hindus, Buddhists, Jains and Sikhs (s.2).
COVERED = {"hindu", "buddhist", "jain", "sikh"}
CHILD = {"M": "son", "F": "daughter"}


class NeedsReview(Exception):
    """A case the rules don't settle. Send it to the revenue office."""


def _label(path):
    # path is the line of descent, e.g. ["son", "daughter"] -> "daughter of predeceased son"
    *up, last = path
    return " of ".join([last] + [f"predeceased {p}" for p in reversed(up)])


def _split(units):
    """units: list of {name: (relation, share within unit)}. Each unit gets an equal part."""
    out = {}
    for u in units:
        for name, (rel, f) in u.items():
            if name in out:
                raise ValueError(f"duplicate name {name!r}: names must be unique")
            out[name] = (rel, f / len(units))
    return out


def _alive_descendants(p):
    return any(c["alive"] or _alive_descendants(c) for c in p.get("children", []))


def _son_branch(p, path):
    """s.10 Rule 4(i): his widow, his surviving children, and each of his predeceased sons' branches
    take equal portions. Class I reaches one level down (son / daughter / widow of a predeceased son
    of a predeceased son)."""
    units = []
    if p.get("spouse"):
        units.append({p["spouse"]: (_label(path[:-1] + ["widow"]) if len(path) > 1 else "widow of predeceased son", Fraction(1))})
    for c in p.get("children", []):
        cpath = path + [CHILD[c["sex"]]]
        if c["alive"]:
            units.append({c["name"]: (_label(cpath), Fraction(1))})
        elif not _alive_descendants(c):
            continue
        elif c["sex"] == "M" and len(path) == 1:
            sub = _son_branch(c, cpath)
            if sub:
                units.append(sub)
        elif c["sex"] == "F" and len(path) == 1:
            # 2005 made "daughter of a predeceased daughter of a predeceased son" Class I, but Rule 4 gives no portion.
            raise NeedsReview(f"{c['name']}: predeceased daughter inside a son's branch; Rule 4 is silent")
        # deeper descendants are not Class I and take nothing
    return _split(units) if units else {}


def _daughter_branch(p, path):
    """s.10 Rule 4(ii): her surviving sons and daughters take equal portions. Her husband takes nothing."""
    for c in p.get("children", []):
        if not c["alive"] and _alive_descendants(c):
            # 2005 added great-grandchildren through her to Class I, but Rule 4(ii) gives no portion.
            raise NeedsReview(f"{c['name']}: predeceased child inside a daughter's branch; Rule 4 is silent")
    units = [{c["name"]: (_label(path + [CHILD[c["sex"]]]), Fraction(1))} for c in p.get("children", []) if c["alive"]]
    return _split(units) if units else {}


REVIEW_WHY = {
    "muslim": ("Muslim owner of agricultural land: the Shariat Act 1937 (s.2) leaves agricultural land out, and we found "
               "no Karnataka amendment bringing it in (Madras and Kerala made one). Which rule applies is for the revenue office."),
    "parsi": "Parsi owner: Indian Succession Act ss.50-56, not built.",
    "other": "religion not recorded or not covered: the revenue office decides which law applies.",
}


def _branch_isa(p, path):
    """Indian Succession Act s.40(2): a predeceased descendant's share goes to their own descendants the same way."""
    units = []
    for c in p.get("children", []):
        cpath = path + [CHILD[c["sex"]]]
        if c["alive"]:
            units.append({c["name"]: (_label(cpath), Fraction(1))})
        elif _alive_descendants(c):
            units.append(_branch_isa(c, cpath))
    return _split(units)


def _living_by_degree(children, depth=1, out=None):
    out = {} if out is None else out
    for c in children:
        if c["alive"]:
            out.setdefault(depth, []).append(c)
        else:
            _living_by_degree(c.get("children", []), depth + 1, out)  # a living person's descendants never inherit here
    return out


def _christian(case):
    """Indian Succession Act 1925, Part V ch. II (Christians and others outside the Hindu/Muslim/Parsi laws).
    s.33(a)/s.35: spouse takes 1/3 when lineal descendants survive; ss.36-40 divide the other 2/3.
    s.37-39: all living descendants in the same degree -> equal shares. s.40: mixed degrees -> per branch.
    s.33A does not apply to Indian Christians (s.33A(5)). No descendants: kindred rules (s.42+), not built."""
    by_degree = _living_by_degree(case.get("children", []))
    if not by_degree:
        raise NeedsReview("Christian owner with no living descendants: kindred rules (ss.33(b), 41-48) apply")
    if len(by_degree) == 1:   # ss.37-39: per head
        (depth, people), = by_degree.items()
        rel = {1: "", 2: "grandchild: ", 3: "great-grandchild: "}.get(depth, "descendant: ")
        desc = _split([{c["name"]: (rel + CHILD[c["sex"]], Fraction(1))} for c in people])
    else:                     # s.40: per branch from the children
        desc = _branch_isa({"children": case.get("children", [])}, [])
    spouse = case.get("spouse")
    rel = "widow" if case["sex"] == "M" else "husband"
    out = {n: (r, f * (Fraction(2, 3) if spouse else 1)) for n, (r, f) in desc.items()}
    if spouse:
        out[spouse] = (rel, Fraction(1, 3))
    return [{"name": n, "relation": r, "share": f} for n, (r, f) in out.items()]


def heirs(case):
    """Return [{"name", "relation", "share"}] with shares as Fractions summing to 1, or raise NeedsReview."""
    religion = (case.get("religion") or "hindu").lower()
    for flag, why in (("will", "a will exists: the will decides, after probate or the office's check"),
                      ("dispute", "family dispute or court case: the revenue court decides")):
        if case.get(flag):
            raise NeedsReview(why)
    if religion == "christian":
        return _christian(case)
    if religion not in COVERED:
        raise NeedsReview(REVIEW_WHY.get(religion, REVIEW_WHY["other"]))
    if case.get("ancestral"):
        raise NeedsReview("ancestral (joint family) land: s.6 notional partition first; daughters are coparceners "
                          "(Vineeta Sharma, 2020). Needs the full coparcenary, so the revenue office works it out")

    units = []
    if case["sex"] == "M":
        if case.get("spouse"):
            units.append({case["spouse"]: ("widow", Fraction(1))})          # Rule 1
        if case.get("mother"):
            units.append({case["mother"]: ("mother", Fraction(1))})         # Rule 2
        for c in case.get("children", []):
            path = [CHILD[c["sex"]]]
            if c["alive"]:
                units.append({c["name"]: (_label(path), Fraction(1))})      # Rule 2
            else:
                b = (_son_branch if c["sex"] == "M" else _daughter_branch)(c, path)  # Rules 3, 4
                if b:
                    units.append(b)
        if not units:
            raise NeedsReview("no Class I heir; Class II / agnates apply")
    else:
        if case.get("spouse"):
            units.append({case["spouse"]: ("husband", Fraction(1))})
        for c in case.get("children", []):
            path = [CHILD[c["sex"]]]
            if c["alive"]:
                units.append({c["name"]: (_label(path), Fraction(1))})
            else:  # s.16 Rule 2: living children of a predeceased child take the parent's share
                kids = [{g["name"]: (_label(path + [CHILD[g["sex"]]]), Fraction(1))}
                        for g in c.get("children", []) if g["alive"]]
                if kids:
                    units.append(_split(kids))
        if not units:
            raise NeedsReview("no child or husband; s.15(1)(b)-(e) and s.15(2) source-of-property rules apply")

    return [{"name": n, "relation": r, "share": f} for n, (r, f) in _split(units).items()]
