import sqlalchemy as sa

from helpers import KEY
from server import admin, db


def test_backup_restore_roundtrip(tmp_path):
    src = f"sqlite:///{tmp_path}/a.db"
    e = db.connect(src)
    admin.seed_demo(e)
    out = tmp_path / "backup.enc"
    admin.backup(src, KEY, out)
    data = out.read_bytes()
    assert "ರಾಮಪ್ಪ".encode() not in data and b"SQLite format" not in data
    dst = f"sqlite:///{tmp_path}/b.db"
    admin.restore(dst, KEY, out)
    with db.connect(dst).connect() as c:
        assert c.execute(sa.select(sa.func.count()).select_from(db.worklist_items)).scalar() == 3


def test_restore_wrong_key_fails(tmp_path):
    from cryptography.fernet import Fernet, InvalidToken
    import pytest
    src = f"sqlite:///{tmp_path}/a.db"
    db.connect(src)
    admin.backup(src, KEY, tmp_path / "b.enc")
    with pytest.raises(InvalidToken):
        admin.restore(f"sqlite:///{tmp_path}/c.db", Fernet.generate_key().decode(), tmp_path / "b.enc")
