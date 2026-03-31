import os
import pytest


@pytest.fixture
def client(tmp_path):
    os.environ["AUTONOMA_DB_PATH"] = str(tmp_path / "test.duckdb")
    # Reload db module to pick up test path
    import importlib
    import autonoma_agents.db as db_mod
    importlib.reload(db_mod)
    db_mod._conn = None

    from autonoma_agents.app import app
    from fastapi.testclient import TestClient
    return TestClient(app)


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "autonoma-agents"
