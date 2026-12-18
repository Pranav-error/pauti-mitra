"""Made-up records for demos and the public Render deploy. Never a real owner."""
from server.ports import LandResult, Place

import difflib
import os

import rtc_reader

DEMO_OWNER = "ರಾಮಪ್ಪ (ಮಾದರಿ / DEMO)"
# The made-up register used when PAUTI_DEMO_REGISTER=1 (the public demo): only these villages and survey numbers exist,
# and the owner is fixed, so a wrong survey number or a dead person who is not the owner is caught, as with the real RTC.
REGISTER_VILLAGES = ("ದೊಡ್ಡಮಸ್ಕಲ್", "Doddamaskal", "ಹೊಸಹಳ್ಳಿ", "Hosahalli")
REGISTER = {"16": ("1", "ರಾಮಪ್ಪ (ಮಾದರಿ / DEMO)"), "23": ("2", "ಸಿದ್ದಮ್ಮ (ಮಾದರಿ / DEMO)"), "41": ("1", "ಹನುಮಯ್ಯ (ಮಾದರಿ / DEMO)")}


def strict():
    return os.environ.get("PAUTI_DEMO_REGISTER") == "1"


def _key(v):
    return rtc_reader.squash(rtc_reader.latin(v))


class DemoSurveyIndex:
    def locate(self, village, survey):
        # spelling-tolerant: the model writes villages in its own Kannada spelling (ದೊಡ್ಡಮಸಕಲ್ಲು for ದೊಡ್ಡಮಸ್ಕಲ್, seen 12-19)
        if strict() and not difflib.get_close_matches(_key(village), {_key(v) for v in REGISTER_VILLAGES}, n=1, cutoff=0.75):
            return []
        return [Place(village=village, dist="0", taluk="0", hobli="0", vlg="0", lgd="DEMO", place_name="DEMO RECORD, not real")]


class DemoLand:
    def __init__(self):
        self.owner_names = None      # None: the deceased's own name + DEMO, so any demo family matches
        self.hissas = ["1"]
        self.down = False

    def lookup(self, place, survey, hissa, hint_owner=None):
        if self.down:
            return LandResult(found=False, website_down=True)
        if strict():
            s, _, h = str(survey).partition("/")   # "24/5" = survey 24, hissa 5
            rec = REGISTER.get(s.strip())
            if not rec or (h or hissa or rec[0]).strip() != rec[0]:
                return LandResult(found=False)
            return LandResult(found=True, hissa=rec[0], owners=[{"name": rec[1], "extent": "2.30.0", "court_stay": "No"}],
                              info={"ongoing_mutation": "No", "source": "DEMO record"})
        if hissa not in self.hissas:
            if len(self.hissas) > 1:
                return LandResult(found=False, need_hissa=list(self.hissas))
            hissa = self.hissas[0]
        names = self.owner_names or [f"{hint_owner} (ಮಾದರಿ / DEMO)" if hint_owner else DEMO_OWNER]
        return LandResult(found=True, hissa=hissa, owners=[{"name": n, "extent": "2.30.0", "court_stay": "No"} for n in names],
                          info={"ongoing_mutation": "No", "source": "DEMO record"})


class DemoRevenue:
    def __init__(self):
        self.pending = []   # mutations to report, for tests and demos
        self.down = False

    def blockers(self, place, survey):
        return [{"check": c, "status": "green", "detail": "none (demo record)", "action": "", "source": "DEMO"}
                for c in ("Pending revenue court case", "Transfer already in progress", "e-Pouthi application already filed")]

    def mutations(self, place, survey):
        if self.down:
            raise OSError("demo portal down")
        return list(self.pending)


class LogMessaging:
    def __init__(self):
        self.sent = []

    def send_text(self, to, text):
        self.sent.append((to, "text", text))

    def send_file(self, to, data, mime, filename):
        self.sent.append((to, "file", filename))
