"""Operator app API in-process (demo record, no network): consent gate, flow order, delete."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.update(PAUTI_DEMO="1", PAUTI_CASES=tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from serve import handle  # noqa: E402

cid = handle("/api/new", {})["id"]
assert "error" in handle("/api/family", {"id": cid, "deceased_name": "x", "deceased_sex": "M"})   # no consent yet
handle("/api/consent", {"id": cid, "given": True})
handle("/api/family", {"id": cid, "deceased_name": "ರಾಮಪ್ಪ", "deceased_sex": "M", "spouse": "ಲಕ್ಷ್ಮಮ್ಮ",
                       "children": [{"name": "ರವಿ", "sex": "M", "alive": True}]})
assert handle("/api/land", {"id": cid, "village": "ದೊಡ್ಡಮಸ್ಕಲ್", "survey": "16"})["found"]
assert {h["name"]: h["share"] for h in handle("/api/heirs", {"id": cid})["heirs"]} == {"ಲಕ್ಷ್ಮಮ್ಮ": "1/2", "ರವಿ": "1/2"}
assert "error" in handle("/api/papers", {"id": cid})                                         # read-back first
handle("/api/readback", {"id": cid}); handle("/api/confirm", {"id": cid})
pdf = handle("/api/papers", {"id": cid})["pdf"]
assert os.path.exists(pdf)
assert "error" in handle("/api/nope", {"id": cid}) and "error" in handle("/api/heirs", {"id": "other"})
assert handle("/api/track", {"id": cid})["stage"] == "not_started"                         # demo record
handle("/api/forget", {"id": cid})
assert not os.path.exists(pdf)
print("ok")
