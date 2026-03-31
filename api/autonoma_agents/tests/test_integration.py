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
    # Reset connection so init_tables runs fresh
    db_mod._conn = None

    from autonoma_agents.app import app
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        yield c


def _mock_claude(text: str) -> MagicMock:
    mock_resp = MagicMock()
    mock_resp.content = [MagicMock(text=text)]
    return mock_resp


def test_full_flow_analyze_simulate_resolve(client):
    """End-to-end: analyze content → simulate → list → resolve → check accuracy."""

    # Step 1: Analyze content
    summary_response = json.dumps({
        "summary": "Fed signals rate pause",
        "key_signals": ["dovish language", "employment concerns"],
    })

    with patch("autonoma_agents.routers.analysis.client") as mock_claude:
        mock_claude.messages.create.return_value = _mock_claude(summary_response)
        analyze_resp = client.post("/analysis/analyze", json={
            "content_text": "The Federal Reserve today signaled a pause in rate hikes...",
            "content_type": "fed_speech",
            "ticker": "SPY",
        })
    assert analyze_resp.status_code == 200
    content_id = analyze_resp.json()["content_id"]

    # Step 2: Run simulation
    agent_predictions = [
        {
            "agent_name": "hawk",
            "direction": "bullish",
            "magnitude": 1.5,
            "confidence": 0.75,
            "signals": ["rate pause"],
            "reasoning": "Dovish Fed supports equities",
        },
        {
            "agent_name": "bull",
            "direction": "bullish",
            "magnitude": 1.5,
            "confidence": 0.75,
            "signals": ["rate pause"],
            "reasoning": "Dovish Fed supports equities",
        },
        {
            "agent_name": "contrarian",
            "direction": "bullish",
            "magnitude": 1.5,
            "confidence": 0.75,
            "signals": ["rate pause"],
            "reasoning": "Dovish Fed supports equities",
        },
    ]

    with patch("autonoma_agents.routers.simulation.agents_service") as mock_agents:
        mock_agents.run_all_agents.return_value = agent_predictions
        sim_resp = client.post("/simulation/simulate", json={
            "content_id": content_id,
            "horizon_days": 5,
        })
    assert sim_resp.status_code == 200
    sim_data = sim_resp.json()
    assert sim_data["consensus_direction"] == "bullish"
    assert len(sim_data["agent_predictions"]) == 3

    # Step 3: List simulations
    list_resp = client.get("/simulation/simulations")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    # Step 4: Get simulation detail
    detail_resp = client.get(f"/simulation/simulations/{sim_data['id']}")
    assert detail_resp.status_code == 200

    # Step 5: List predictions (should have one from the simulation since ticker=SPY)
    pred_resp = client.get("/outcomes/predictions")
    assert pred_resp.status_code == 200
    preds = pred_resp.json()
    assert len(preds) == 1
    pred_id = preds[0]["id"]

    # Step 6: Resolve prediction
    resolve_resp = client.post(f"/outcomes/predictions/{pred_id}/resolve", json={
        "actual_pct_change": 2.1,
    })
    assert resolve_resp.status_code == 200
    assert resolve_resp.json()["prediction_correct"] is True

    # Step 7: Check accuracy
    acc_resp = client.get("/outcomes/accuracy")
    assert acc_resp.status_code == 200
    acc = acc_resp.json()
    assert acc["total_predictions"] == 1
    assert acc["resolved"] == 1
    assert acc["correct"] == 1
    assert acc["accuracy_pct"] == 100.0
