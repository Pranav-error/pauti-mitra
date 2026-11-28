"""ASGI entry point: uvicorn server.main:app. With demo adapters, the first start seeds the demo officer and work-list."""
from server import admin
from server.api import create_app
from server.config import load_settings

settings = load_settings()
app = create_app(settings)
if settings.adapters == "demo":
    admin.seed_demo(app.state.engine)
