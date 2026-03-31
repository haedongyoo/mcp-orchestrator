# tests/test_analysis_router.py
import os
import json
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
    from fastapi.testclient import TestClient
    return TestClient(app)


def test_analyze_stores_content_and_returns_summary(client):
    mock_resp = MagicMock()
    mock_resp.content = [MagicMock(text=json.dumps({
        "summary": "Strong earnings beat",
        "key_signals": ["revenue up 20%", "raised guidance"],
    }))]

    with patch("autonoma_agents.routers.analysis.client") as mock_claude:
        mock_claude.messages.create.return_value = mock_resp
        response = client.post("/analysis/analyze", json={
            "content_text": "Revenue grew 20% year over year...",
            "content_type": "earnings_call",
            "ticker": "AAPL",
        })

    assert response.status_code == 200
    data = response.json()
    assert "content_id" in data
    assert data["summary"] == "Strong earnings beat"
    assert len(data["key_signals"]) == 2


def test_market_snapshot_returns_data(client):
    mock_data = {
        "ticker": "AAPL",
        "current_price": 150.0,
        "change_pct": 2.5,
        "volume": 1000000,
        "period_high": 155.0,
        "period_low": 140.0,
    }

    with patch("autonoma_agents.routers.analysis.market_service") as mock_svc:
        mock_svc.fetch_snapshot.return_value = mock_data
        response = client.get("/analysis/market-snapshot/AAPL")

    assert response.status_code == 200
    assert response.json()["ticker"] == "AAPL"


def test_ingest_market_data_stores_and_returns(client):
    mock_data = {
        "ticker": "AAPL",
        "current_price": 150.0,
        "change_pct": 2.5,
        "volume": 1000000,
        "period_high": 155.0,
        "period_low": 140.0,
    }

    with patch("autonoma_agents.routers.analysis.market_service") as mock_svc:
        mock_svc.fetch_snapshot.return_value = mock_data
        response = client.post("/analysis/ingest-market-data", json={
            "ticker": "AAPL",
            "period": "5d",
        })

    assert response.status_code == 200
    assert response.json()["ticker"] == "AAPL"
