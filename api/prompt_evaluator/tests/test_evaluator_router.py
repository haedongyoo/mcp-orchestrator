import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    from prompt_evaluator.app import app
    return TestClient(app)


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_generate_dataset_endpoint(client):
    mock_dataset = [
        {"prompt_inputs": {"x": "1"}, "solution_criteria": ["ok"],
         "task_description": "test", "scenario": "scenario1"}
    ]
    with patch("prompt_evaluator.routers.evaluator.service") as mock_svc:
        mock_svc.generate_dataset.return_value = mock_dataset
        response = client.post("/evaluate/generate-dataset", json={
            "task_description": "test task",
            "prompt_inputs_spec": {"variables": {"x": "number"}},
            "num_cases": 1,
        })
    assert response.status_code == 200
    data = response.json()
    assert "dataset_id" in data
    assert len(data["test_cases"]) == 1
