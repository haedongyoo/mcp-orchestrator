from __future__ import annotations

# autonoma_agents/routers/analysis.py
import re
import uuid
import json
from fastapi import APIRouter, HTTPException
from anthropic import Anthropic
from autonoma_agents.db import get_conn, init_tables
from autonoma_agents.schemas import (
    AnalyzeRequest, AnalyzeResponse,
    IngestMarketDataRequest, MarketDataResponse,
)
from autonoma_agents.services.market_data import MarketDataService

router = APIRouter(prefix="/analysis", tags=["analysis"])
client = Anthropic()
market_service = MarketDataService()

SUMMARIZE_SYSTEM = """Analyze the following investment content and return JSON:
{
    "summary": "<2-3 sentence summary>",
    "key_signals": ["<signal 1>", "<signal 2>", ...]
}
Return ONLY valid JSON, no markdown fencing."""


@router.post("/analyze", response_model=AnalyzeResponse, operation_id="analyze")
def analyze(req: AnalyzeRequest):
    content_id = str(uuid.uuid4())

    init_tables()
    conn = get_conn()
    conn.execute(
        """INSERT INTO investment_content (id, content_text, content_type, ticker, speaker, source_url, metadata)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        [content_id, req.content_text, req.content_type, req.ticker,
         req.speaker, req.source_url, json.dumps(req.metadata) if req.metadata else None],
    )

    response = client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=500,
        temperature=0.0,
        system=SUMMARIZE_SYSTEM,
        messages=[{"role": "user", "content": req.content_text}],
    )
    raw_text = response.content[0].text
    # Strip markdown code fences if the model wraps its JSON response
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", raw_text.strip())
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    result = json.loads(cleaned)

    return AnalyzeResponse(
        content_id=content_id,
        summary=result["summary"],
        key_signals=result["key_signals"],
    )


@router.post("/ingest-market-data", response_model=MarketDataResponse, operation_id="ingest_market_data")
def ingest_market_data(req: IngestMarketDataRequest):
    data = market_service.fetch_snapshot(req.ticker, req.period)
    return MarketDataResponse(**data)


@router.get("/market-snapshot/{ticker}", response_model=MarketDataResponse, operation_id="market_snapshot")
def market_snapshot(ticker: str):
    data = market_service.fetch_snapshot(ticker)
    return MarketDataResponse(**data)
