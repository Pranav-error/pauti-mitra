"""Settings, from the environment only (never from files in the repo)."""
import os
from dataclasses import dataclass
from typing import Mapping

MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


@dataclass(frozen=True)
class Settings:
    adapters: str
    database_url: str
    secret_key: str
    fernet_key: str
    chrome: str
    retention_days: int = 90
    track_interval_days: int = 7
    portal_rate: float = 1.0
    survey_db: str | None = None
    files_dir: str = "files"
    wa_token: str | None = None
    wa_phone_id: str | None = None
    wa_app_secret: str | None = None
    wa_verify: str | None = None
    jobs: bool = False
    lyzr_api_key: str | None = None
    lyzr_agent_id: str | None = None
    ask_daily_cap: int = 300


def load_settings(env: Mapping[str, str] = os.environ) -> Settings:
    for k in ("PAUTI_SECRET", "PAUTI_FERNET_KEY"):
        if not env.get(k):
            raise RuntimeError(f"{k} is not set")
    adapters = env.get("PAUTI_ADAPTERS", "demo")
    if adapters not in ("demo", "public"):
        raise RuntimeError("PAUTI_ADAPTERS must be demo or public")
    return Settings(
        adapters=adapters,
        database_url=env.get("DATABASE_URL", "sqlite:///pauti.db"),
        secret_key=env["PAUTI_SECRET"],
        fernet_key=env["PAUTI_FERNET_KEY"],
        chrome=env.get("CHROME", MAC_CHROME),
        retention_days=int(env.get("RETENTION_DAYS", 90)),
        track_interval_days=int(env.get("TRACK_INTERVAL_DAYS", 7)),
        portal_rate=float(env.get("PORTAL_RATE", 1.0)),
        survey_db=env.get("SURVEY_DB"),
        files_dir=env.get("PAUTI_FILES", "files"),
        wa_token=env.get("WA_TOKEN"), wa_phone_id=env.get("WA_PHONE_ID"),
        wa_app_secret=env.get("WA_APP_SECRET"), wa_verify=env.get("WA_VERIFY"),
        jobs=env.get("PAUTI_JOBS") == "1",
        lyzr_api_key=env.get("LYZR_API_KEY"), lyzr_agent_id=env.get("LYZR_AGENT_ID"),
        ask_daily_cap=int(env.get("ASK_DAILY_CAP", 300)),
    )
