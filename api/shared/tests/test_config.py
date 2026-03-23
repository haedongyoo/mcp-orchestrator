import os
import pytest


def test_settings_loads_from_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5432/testdb")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    monkeypatch.setenv("SERVICE_URLS", "http://svc1:8000,http://svc2:8001")

    from shared.config import Settings
    s = Settings()
    assert s.database_url == "postgresql+psycopg://u:p@localhost:5432/testdb"
    assert s.anthropic_api_key == "sk-ant-test"
    assert s.service_urls == ["http://svc1:8000", "http://svc2:8001"]


def test_settings_service_urls_parses_csv(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5432/testdb")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    monkeypatch.setenv("SERVICE_URLS", "http://a:8000")

    from shared.config import Settings
    s = Settings()
    assert s.service_urls == ["http://a:8000"]
