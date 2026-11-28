from cryptography.fernet import Fernet

from server.config import load_settings

KEY = Fernet.generate_key().decode()


def settings(tmp=None, adapters="demo", **env):
    e = {"PAUTI_SECRET": "test-secret", "PAUTI_FERNET_KEY": KEY, "DATABASE_URL": "sqlite://", "PAUTI_ADAPTERS": adapters}
    if tmp is not None:
        e["PAUTI_FILES"] = str(tmp)
    e.update({k: str(v) for k, v in env.items()})
    return load_settings(e)
