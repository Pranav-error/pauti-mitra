"""ASGI entry point: uvicorn server.main:app. With demo adapters, the first start seeds the demo officer and work-list."""
from server import admin
from server.api import create_app
from server.config import load_settings

settings = load_settings()
app = create_app(settings)


def seed_samples(app):
    """Demo only: give judges data on first load (they cannot realistically type names). Runs on an empty demo database,
    through the real API, so the examples are exactly what the app produces. PAUTI_NO_SAMPLES=1 turns it off (tests)."""
    import os
    from fastapi.testclient import TestClient
    if os.environ.get("PAUTI_NO_SAMPLES"):
        return
    c = TestClient(app)
    if c.post("/api/login", json={"phone": "demo", "password": "demo"}).status_code != 200:
        return
    items = c.get("/api/worklist").json()["items"]
    if len(items) < 2 or any(i.get("case_id") for i in items):
        return
    kid = lambda name, sex, alive=True, **k: {"name": name, "sex": sex, "alive": alive, **k}

    def start(item, family):
        cid = c.post("/api/cases", json={"worklist_item_id": item["id"]}).json()["id"]
        c.post(f"/api/cases/{cid}/consent", json={"given": True})
        c.post(f"/api/cases/{cid}/family", json={"draft_id": f"sample-{cid}", "deceased_sex": "M", "religion": "hindu", **family})
        return cid

    # Ramappa: a full case up to the family's "yes", so the papers step is next
    a = start(items[0], {"deceased_name": "ರಾಮಪ್ಪ", "date_of_death": "2025-03-12", "spouse": "ಲಕ್ಷ್ಮಮ್ಮ",
                         "children": [kid("ರವಿ", "M"), kid("ಸುಜಾತ", "F"),
                                      kid("ಮಂಜು", "M", False, spouse="ಗೀತಾ", children=[kid("ಅನಿಲ್", "M")])]})
    c.post(f"/api/cases/{a}/land", json={"village": "ದೊಡ್ಡಮಸ್ಕಲ್", "survey": "16", "hissa": "1"})
    for step in ("blockers", "heirs", "readback", "confirm"):
        c.post(f"/api/cases/{a}/{step}", json={})
    # Siddamma: family saved, with two daughters (one married), land step next
    start(items[1], {"deceased_name": "ಸಿದ್ದಮ್ಮ", "deceased_sex": "F", "date_of_death": "2025-06-02",
                     "children": [kid("ಶಿವು", "M"), kid("ಲಕ್ಷ್ಮೀ", "F"), kid("ಭಾರತಿ", "F")]})


if settings.adapters == "demo":
    admin.seed_demo(app.state.engine)
    seed_samples(app)
