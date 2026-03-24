"""
Integration test — requires docker-compose up.
Run: docker compose up -d && pytest tests/test_integration.py -v
"""
import os
import pytest
import httpx

BASE = os.environ.get("CADDY_BASE_URL", "http://localhost")

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_INTEGRATION") != "1",
    reason="Set RUN_INTEGRATION=1 and docker compose up first",
)


@pytest.mark.asyncio
async def test_prompt_evaluator_health():
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{BASE}/services/prompt-evaluator/health")
    assert r.status_code == 200
    assert r.json()["service"] == "prompt-evaluator"


@pytest.mark.asyncio
async def test_prompt_helper_health():
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{BASE}/services/prompt-helper/health")
    assert r.status_code == 200
    assert r.json()["service"] == "prompt-helper"


@pytest.mark.asyncio
async def test_prompt_helper_analyze():
    async with httpx.AsyncClient() as client:
        r = await client.post(f"{BASE}/helper/analyze", json={
            "prompt": "Tell me about dogs",
        }, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert "clarity_score" in data
    assert "suggestions" in data


@pytest.mark.asyncio
async def test_prompt_evaluator_openapi_exposed():
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{BASE}/services/prompt-evaluator/openapi.json")
    assert r.status_code == 200
    spec = r.json()
    assert "paths" in spec
