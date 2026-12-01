from app.config import _database_url


def test_postgres_scheme_is_normalized(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@host:5432/db")
    assert _database_url() == "postgresql://u:p@host:5432/db"


def test_postgresql_scheme_is_kept(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@host:5432/db")
    assert _database_url() == "postgresql://u:p@host:5432/db"
