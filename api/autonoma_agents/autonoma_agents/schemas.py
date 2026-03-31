from __future__ import annotations

from pydantic import BaseModel


# --- Analysis ---

class AnalyzeRequest(BaseModel):
    content_text: str
    content_type: str = "news"  # earnings_call, fed_speech, news, research_note
    ticker: str | None = None
    speaker: str | None = None
    source_url: str | None = None
    metadata: dict | None = None


class ContentRecord(BaseModel):
    id: str
    content_text: str
    content_type: str
    ticker: str | None
    speaker: str | None
    source_url: str | None
    metadata: dict | None
    created_at: str


class AnalyzeResponse(BaseModel):
    content_id: str
    summary: str
    key_signals: list[str]


class IngestMarketDataRequest(BaseModel):
    ticker: str
    period: str = "5d"  # yfinance period string


class MarketDataResponse(BaseModel):
    ticker: str
    current_price: float
    change_pct: float
    volume: int
    period_high: float
    period_low: float


# --- Simulation ---

class SimulateRequest(BaseModel):
    content_id: str
    horizon_days: int = 5


class AgentPrediction(BaseModel):
    agent_name: str
    direction: str       # bullish / bearish / neutral
    magnitude: float     # expected % move
    confidence: float    # 0-1
    signals: list[str]
    reasoning: str


class SimulationResponse(BaseModel):
    id: str
    content_id: str
    consensus_direction: str
    consensus_magnitude: float
    consensus_confidence: float
    agent_predictions: list[AgentPrediction]
    debate_summary: str | None
    debate_rounds_used: int
    created_at: str


class SimulationListItem(BaseModel):
    id: str
    content_id: str
    consensus_direction: str
    consensus_confidence: float
    debate_rounds_used: int
    created_at: str


# --- Outcomes ---

class ResolveRequest(BaseModel):
    actual_pct_change: float


class PredictionRecord(BaseModel):
    id: str
    simulation_id: str
    ticker: str
    predicted_direction: str
    predicted_confidence: float
    horizon_days: int
    actual_pct_change: float | None
    outcome_resolved: bool
    prediction_correct: bool | None
    created_at: str
    resolved_at: str | None


class AccuracyResponse(BaseModel):
    total_predictions: int
    resolved: int
    pending: int
    correct: int
    incorrect: int
    accuracy_pct: float | None  # None if no resolved predictions
