"""Live public portals (Bhoomi View RTC, e-Chawadi), rate-limited and cached. No agreement needed, no login."""
import bhoomi
import blockers as blockers_mod
import rtc_reader

from server.adapters.limits import RateLimiter, TTLCache
from server.ports import LandResult, Place


class _Polite:
    def __init__(self, limiter, cache):
        self.limiter, self.cache = limiter, cache

    def _cached(self, portal, key, fn):
        hit = self.cache.get((portal, key))
        if hit is not None:
            return hit
        self.limiter.wait(portal)
        val = fn()
        self.cache.put((portal, key), val)
        return val


class PublicSurveyIndex(_Polite):
    def __init__(self, db, limiter, cache):
        super().__init__(limiter, cache)
        self.db = db

    def locate(self, village, survey):
        cands = rtc_reader.locate({"village": village, "survey": survey}, self.db) or []
        want = {rtc_reader.squash(village), rtc_reader.squash(rtc_reader.latin(village))}
        cands = [c for c in cands if rtc_reader.squash(c["village"]) in want] or cands[:1]  # never offer a look-alike
        out = [Place(**{k: c[k] for k in ("village", "dist", "taluk", "hobli", "vlg", "lgd")}) for c in cands]
        if len(out) > 1:
            for p in out:
                p.place_name = self._cached("bhoomi", ("place", p.dist, p.taluk), lambda p=p: bhoomi.place_name(p.dist, p.taluk))
        return out


class PublicLand(_Polite):
    def lookup(self, place, survey, hissa, hint_owner=None):
        def fetch():
            self.limiter.wait("bhoomi")
            f = bhoomi.open_survey(place.dist, place.taluk, place.hobli, place.vlg, survey)
            sur, hs = bhoomi.hissas(f)
            if not hs:
                return LandResult(found=False)
            pick = next((v for v, label in hs if hissa and label == str(hissa).strip()), None)
            if not pick and len(hs) > 1:
                return LandResult(found=False, need_hissa=[label for _, label in hs])
            pick = pick or hs[0][0]
            info = bhoomi.owners(f, pick)
            owners = info.pop("owners")
            return LandResult(found=True, owners=owners, hissa=dict(hs)[pick], info={"surnoc": sur, **info})
        key = ("land", place.code, survey, hissa)
        hit = self.cache.get(key)
        if hit is not None:
            return hit
        try:
            r = fetch()
        except OSError:
            return LandResult(found=False, website_down=True)
        if r.found:
            self.cache.put(key, r)
        return r


class PublicRevenue(_Polite):
    @staticmethod
    def _loc(place, survey):
        return {"dist": place.dist, "taluk": place.taluk, "hobli": place.hobli, "village_code": place.code, "survey": survey}

    def blockers(self, place, survey):
        return self._cached("echawadi", ("blockers", place.code, survey), lambda: blockers_mod.blockers(self._loc(place, survey)))

    def mutations(self, place, survey):
        # tracking must see fresh data: no cache; errors propagate (the job records "unknown")
        self.limiter.wait("echawadi")
        return blockers_mod.parse_mutations(blockers_mod._echawadi("GetActiveCasesofMutationStatus", self._loc(place, survey)))
