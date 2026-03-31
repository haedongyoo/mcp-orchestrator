import os
import uuid
import pytest


@pytest.fixture
def client(tmp_path):
    os.environ["AUTONOMA_DB_PATH"] = str(tmp_path / "test.duckdb")
    import importlib
    import autonoma_agents.db as db_mod
    importlib.reload(db_mod)
    db_mod._conn = None

    from autonoma_agents.app import app
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        yield c


def _seed_prediction(pred_id: str, sim_id: str, direction: str = "up"):
    from autonoma_agents.db import get_conn
    get_conn().execute(
        """INSERT INTO predictions
           (id, simulation_id, ticker, predicted_direction, predicted_confidence, horizon_days)
           VALUES (?, ?, ?, ?, ?, ?)""",
        [pred_id, sim_id, "AAPL", direction, 0.8, 5],
    )


def test_list_predictions_empty(client):
    response = client.get("/outcomes/predictions")
    assert response.status_code == 200
    assert response.json() == []


def test_resolve_prediction_correct(client):
    pred_id = str(uuid.uuid4())
    sim_id = str(uuid.uuid4())
    _seed_prediction(pred_id, sim_id, direction="up")

    response = client.post(f"/outcomes/predictions/{pred_id}/resolve", json={
        "actual_pct_change": 3.2,
    })
    assert response.status_code == 200
    data = response.json()
    assert data["outcome_resolved"] is True
    assert data["prediction_correct"] is True
    assert data["actual_pct_change"] == 3.2


def test_resolve_prediction_incorrect(client):
    pred_id = str(uuid.uuid4())
    sim_id = str(uuid.uuid4())
    _seed_prediction(pred_id, sim_id, direction="up")

    response = client.post(f"/outcomes/predictions/{pred_id}/resolve", json={
        "actual_pct_change": -2.0,
    })
    assert response.status_code == 200
    assert response.json()["prediction_correct"] is False


def test_resolve_prediction_not_found(client):
    response = client.post("/outcomes/predictions/nonexistent/resolve", json={
        "actual_pct_change": 1.0,
    })
    assert response.status_code == 404


def test_accuracy_stats(client):
    pred1 = str(uuid.uuid4())
    pred2 = str(uuid.uuid4())
    sim_id = str(uuid.uuid4())
    _seed_prediction(pred1, sim_id, direction="up")
    _seed_prediction(pred2, sim_id, direction="down")

    # Resolve pred1 as correct (up, positive change)
    client.post(f"/outcomes/predictions/{pred1}/resolve", json={"actual_pct_change": 5.0})
    # Resolve pred2 as incorrect (down, but positive change)
    client.post(f"/outcomes/predictions/{pred2}/resolve", json={"actual_pct_change": 2.0})

    response = client.get("/outcomes/accuracy")
    assert response.status_code == 200
    data = response.json()
    assert data["total_predictions"] == 2
    assert data["resolved"] == 2
    assert data["correct"] == 1
    assert data["incorrect"] == 1
    assert data["accuracy_pct"] == 50.0
