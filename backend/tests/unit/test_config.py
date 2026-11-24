from app.core.config import Settings


def test_settings_default_values() -> None:
    settings = Settings()
    assert settings.ENVIRONMENT in ["development", "production", "test"]
    assert settings.CORPUS_VERSION == "v1.0-pilot"
    assert "postgresql" in settings.DATABASE_URL or "sqlite" in settings.DATABASE_URL
    assert "redis" in settings.REDIS_URL
    assert "bolt" in settings.NEO4J_URI or "neo4j" in settings.NEO4J_URI


def test_settings_env_override(monkeypatch: object) -> None:
    from pytest import MonkeyPatch

    mp = MonkeyPatch()
    mp.setenv("CORPUS_VERSION", "v2.0-test")
    settings = Settings()
    assert settings.CORPUS_VERSION == "v2.0-test"
    mp.undo()
