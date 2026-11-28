"""Operator app: a village officer or service-centre operator prepares a family's pouthi pack on one screen.

No AI in this path: the operator types the family, and the same tested tools run (Bhoomi lookup, blockers, heir rules,
read-back, papers). Python standard library only.

Run:  PAUTI_DB=... python app/serve.py      then open http://127.0.0.1:8765
      PAUTI_DEMO=1 python app/serve.py      made-up land record, for demos
Local only (binds 127.0.0.1): case files hold family data.
"""
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "engine"))
import agent  # noqa: E402

CASES = {}  # id -> agent.Case  # ponytail: in-memory registry, one operator per process; a DB when several share it
ACTIONS = {"consent": "record_consent", "family": "record_family", "land": "find_land", "blockers": "check_blockers",
           "heirs": "compute_heirs", "readback": "read_back", "confirm": "confirm_details", "papers": "make_papers", "track": "track_transfer",
           "forget": "forget_case"}


def handle(path, body):
    """POST /api/new -> {id}; POST /api/<action> {id, ...args} -> tool result. Same tools the voice agent uses."""
    if path == "/api/new":
        cid = time.strftime("op-%Y%m%d-%H%M%S")
        CASES[cid] = agent.Case(cid)
        return {"id": cid}
    action = path.removeprefix("/api/")
    case = CASES.get(body.pop("id", None))
    if action not in ACTIONS or not case:
        return {"error": "unknown action or case"}
    result = getattr(case, ACTIONS[action])(**body)
    case.save()
    return result


class H(BaseHTTPRequestHandler):
    def _send(self, code, data, ctype="application/json"):
        raw = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/":
            return self._send(200, (ROOT / "operator.html").read_bytes(), "text/html; charset=utf-8")
        if self.path.startswith("/pack/"):
            cid = self.path.removeprefix("/pack/")
            pdf = agent.CASES / f"{cid}-pack.pdf"
            if cid in CASES and pdf.exists():
                return self._send(200, pdf.read_bytes(), "application/pdf")
        self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            self._send(200, handle(self.path, body))
        except Exception as e:  # noqa: BLE001 - show the operator, keep serving
            self._send(200, {"error": f"{type(e).__name__}: {e}"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8765))
    print(f"Pauti Mitra operator app: http://127.0.0.1:{port}" + ("  (DEMO record)" if os.environ.get("PAUTI_DEMO") else ""))
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
