"""Made-up records for demos and the public Render deploy. Never a real owner."""
from server.ports import LandResult, Place

DEMO_OWNER = "ರಾಮಪ್ಪ (ಮಾದರಿ / DEMO)"


class DemoSurveyIndex:
    def locate(self, village, survey):
        return [Place(village=village, dist="0", taluk="0", hobli="0", vlg="0", lgd="DEMO", place_name="DEMO RECORD, not real")]


class DemoLand:
    def __init__(self):
        self.owner_names = None      # None: the deceased's own name + DEMO, so any demo family matches
        self.hissas = ["1"]
        self.down = False

    def lookup(self, place, survey, hissa, hint_owner=None):
        if self.down:
            return LandResult(found=False, website_down=True)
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
