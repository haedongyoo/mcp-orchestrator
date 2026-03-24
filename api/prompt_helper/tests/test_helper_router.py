import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    from prompt_helper.app import app
    return TestClient(app)


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "prompt-helper"


def test_analyze_endpoint(client):
    mock_result = {
        "clarity_score": 7, "specificity_score": 5, "overall_score": 6,
        "issues": ["vague"], "suggestions": ["be specific"],
    }
    with patch("prompt_helper.routers.helper.service") as mock_svc:
        mock_svc.analyze_prompt.return_value = mock_result
        response = client.post("/helper/analyze", json={"prompt": "test prompt"})
    assert response.status_code == 200
    assert response.json()["clarity_score"] == 7


def test_suggest_endpoint(client):
    mock_result = {
        "suggested_prompts": ["better 1", "better 2"],
        "rationale": ["reason 1", "reason 2"],
    }
    with patch("prompt_helper.routers.helper.service") as mock_svc:
        mock_svc.suggest_prompts.return_value = mock_result
        response = client.post("/helper/suggest", json={
            "prompt": "test", "num_variants": 2,
        })
    assert response.status_code == 200
    assert len(response.json()["suggested_prompts"]) == 2
