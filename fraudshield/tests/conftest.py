import pytest


@pytest.fixture(autouse=True)
def temporary_journal(tmp_path, monkeypatch):
    """Les tests n'écrivent jamais dans le vrai journal."""
    monkeypatch.setenv("FRAUDSHIELD_JOURNAL", str(tmp_path / "decisions.db"))
