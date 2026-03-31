from __future__ import annotations

# tests/test_simulation_router.py
import os
import json
import uuid
import pytest
from unittest.mock import patch, MagicMock


@pytest.fixture
def client(tmp_path):
    os.environ["AUTONOMA_DB_PATH"] = str(tmp_path / "test.duckdb")
    import importlib
    import autonoma_agents.db as db_mod
    importlib.reload(db_mod)
    db_mod._conn = None

    from autonoma_agents.app import app
    from autonoma_agents.db import init_tables
    from fastapi.testclient import TestClient
    init_tables()
    return TestClient(app)


def _seed_content(content_id: str):
    from autonoma_agents.db import get_conn
    get_conn().execute(
        "INSERT INTO investment_content (id, content_text, content_type) VALUES (?, ?, ?)",
        [content_id, "Test content", "news"],
    )


def _agent_predictions():
    return [
        {"agent_name": "hawk", "direction": "bullish", "magnitude": 2.0, "confidence": 0.8,
         "signals": ["rate pause"], "reasoning": "Dovish tone"},
        {"agent_name": "bull", "direction": "bullish", "magnitude": 3.0, "confidence": 0.9,
         "signals": ["growth"], "reasoning": "Strong growth"},
        {"agent_name": "contrarian", "direction": "bullish", "magnitude": 1.0, "confidence": 0.6,
         "signals": ["momentum"], "reasoning": "Trend continuation"},
    ]


def test_simulate_creates_simulation_and_prediction(client):
    content_id = str(uuid.uuid4())
    _seed_content(content_id)

    with patch("autonoma_agents.routers.simulation.agents_service") as mock_agents:
        mock_agents.run_all_agents.return_value = _agent_predictions()
        response = client.post("/simulation/simulate", json={
            "content_id": content_id,
            "horizon_days": 5,
        })

    assert response.status_code == 200
    data = response.json()
    assert data["consensus_direction"] == "bullish"
    assert len(data["agent_predictions"]) == 3
    assert data["debate_rounds_used"] == 0


def test_list_simulations(client):
    content_id = str(uuid.uuid4())
    _seed_content(content_id)

    with patch("autonoma_agents.routers.simulation.agents_service") as mock_agents:
        mock_agents.run_all_agents.return_value = _agent_predictions()
        client.post("/simulation/simulate", json={"content_id": content_id})

    response = client.get("/simulation/simulations")
    assert response.status_code == 200
    assert len(response.json()) >= 1


def test_get_simulation_by_id(client):
    content_id = str(uuid.uuid4())
    _seed_content(content_id)

    with patch("autonoma_agents.routers.simulation.agents_service") as mock_agents:
        mock_agents.run_all_agents.return_value = _agent_predictions()
        create_resp = client.post("/simulation/simulate", json={"content_id": content_id})

    sim_id = create_resp.json()["id"]
    response = client.get(f"/simulation/simulations/{sim_id}")
    assert response.status_code == 200
    assert response.json()["id"] == sim_id


def test_get_simulation_not_found(client):
    response = client.get("/simulation/simulations/nonexistent")
    assert response.status_code == 404
