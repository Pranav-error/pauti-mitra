import subprocess
import sys

import pytest
from cryptography.fernet import Fernet

from conftest import ROOT


@pytest.mark.parametrize("script", ["test_heirs.py", "tracker.py", "voice.py", "papers.py"])
def test_engine_selfcheck(script):
    r = subprocess.run([sys.executable, script], cwd=ROOT / "engine", capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stderr[-2000:]
    if script == "test_heirs.py":
        assert sum(l.startswith("ok") for l in r.stdout.splitlines()) == 11


def test_load_settings_defaults():
    from server.config import load_settings
    s = load_settings({"PAUTI_SECRET": "s", "PAUTI_FERNET_KEY": Fernet.generate_key().decode()})
    assert (s.adapters, s.retention_days, s.track_interval_days, s.portal_rate) == ("demo", 90, 7, 1.0)


def test_load_settings_requires_secret():
    from server.config import load_settings
    with pytest.raises(RuntimeError):
        load_settings({"PAUTI_FERNET_KEY": "k"})
