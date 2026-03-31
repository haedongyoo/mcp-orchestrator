# Autonoma Agents Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a FastAPI service with 3 analyst agents that analyze investment content, run multi-agent simulations with debate, and track prediction accuracy — all auto-discovered by the MCP Gateway.

**Architecture:** Single FastAPI service at `api/autonoma_agents/` using embedded DuckDB for storage (no Postgres dependency). Three router groups (analysis, simulation, outcomes) backed by three services (analyst_agents, simulation_engine, market_data). Anthropic SDK with `claude-haiku-4-5` for agent LLM calls.

**Tech Stack:** Python 3.12, FastAPI, DuckDB, Anthropic SDK, yfinance, Pydantic v2

**Spec:** `docs/superpowers/specs/2026-03-30-autonoma-agents-design.md`

**Pattern reference:** `api/prompt_evaluator/` — follow its Dockerfile, pyproject.toml, app.py, router/service split, and test structure.

---

## File Structure

```
api/autonoma_agents/
├── Dockerfile
├── pyproject.toml
└── autonoma_agents/
    ├── __init__.py
    ├── app.py                    # FastAPI app, lifespan (DB init), /health
    ├── db.py                     # DuckDB connection singleton + table creation
    ├── schemas.py                # All Pydantic request/response models
    ├── routers/
    │   ├── __init__.py
    │   ├── analysis.py           # POST /analyze, POST /ingest-market-data, GET /market-snapshot/{ticker}
    │   ├── simulation.py         # POST /simulate, GET /simulations, GET /simulations/{id}
    │   └── outcomes.py           # POST /predictions/{id}/resolve, GET /accuracy, GET /predictions
    └── services/
        ├── __init__.py
        ├── analyst_agents.py     # 3 agent personas + Claude API calls
        ├── simulation_engine.py  # Aggregation, disagreement detection, debate rounds
        └── market_data.py        # Yahoo Finance fetcher via yfinance

Modified existing files:
  - docker-compose.yml            # Add autonoma-agents service + autonoma_data volume
```

---

### Task 1: Project Scaffold — pyproject.toml, Dockerfile, empty packages

**Files:**
- Create: `api/autonoma_agents/pyproject.toml`
- Create: `api/autonoma_agents/Dockerfile`
- Create: `api/autonoma_agents/autonoma_agents/__init__.py`
- Create: `api/autonoma_agents/autonoma_agents/routers/__init__.py`
- Create: `api/autonoma_agents/autonoma_agents/services/__init__.py`

- [ ] **Step 1: Create pyproject.toml**

```toml
[project]
name = "autonoma-agents"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "anthropic>=0.40",
    "duckdb>=1.0",
    "yfinance>=0.2",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "httpx>=0.27", "pytest-asyncio>=0.23"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["autonoma_agents"]
```

- [ ] **Step 2: Create Dockerfile**

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY api/autonoma_agents /app/service
RUN pip install --no-cache-dir /app/service

EXPOSE 8003
CMD ["uvicorn", "autonoma_agents.app:app", "--host", "0.0.0.0", "--port", "8003"]
```

Note: No shared module needed — this service uses DuckDB, not Postgres/SQLAlchemy.

- [ ] **Step 3: Create empty __init__.py files**

Create these three empty files:
- `api/autonoma_agents/autonoma_agents/__init__.py`
- `api/autonoma_agents/autonoma_agents/routers/__init__.py`
- `api/autonoma_agents/autonoma_agents/services/__init__.py`

- [ ] **Step 4: Commit scaffold**

```bash
git add api/autonoma_agents/pyproject.toml api/autonoma_agents/Dockerfile api/autonoma_agents/autonoma_agents/__init__.py api/autonoma_agents/autonoma_agents/routers/__init__.py api/autonoma_agents/autonoma_agents/services/__init__.py
git commit -m "feat(autonoma): scaffold project with pyproject.toml and Dockerfile"
```

---

### Task 2: DuckDB Layer — Connection + Table Init

**Files:**
- Create: `api/autonoma_agents/autonoma_agents/db.py`
- Create: `api/autonoma_agents/tests/__init__.py`
- Create: `api/autonoma_agents/tests/test_db.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_db.py
import os
import tempfile
import duckdb
import pytest


def test_init_tables_creates_all_four_tables(tmp_path):
    db_path = str(tmp_path / "test.duckdb")
    os.environ["AUTONOMA_DB_PATH"] = db_path

    # Force reimport to pick up new env var
    import importlib
    import autonoma_agents.db as db_mod
    importlib.reload(db_mod)

    db_mod.init_tables()

    conn = duckdb.connect(db_path, read_only=True)
    tables = [row[0] for row in conn.execute("SHOW TABLES").fetchall()]
    conn.close()

    assert "investment_content" in tables
    assert "simulations" in tables
    assert "predictions" in tables
    assert "agent_config" in tables


def test_get_conn_returns_duckdb_connection(tmp_path):
    db_path = str(tmp_path / "test.duckdb")
    os.environ["AUTONOMA_DB_PATH"] = db_path

    import importlib
    import autonoma_agents.db as db_mod
    importlib.reload(db_mod)

    conn = db_mod.get_conn()
    assert conn is not None
    # Verify it's usable
    result = conn.execute("SELECT 1").fetchone()
    assert result == (1,)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd api/autonoma_agents && pip install -e ".[dev]" && pytest tests/test_db.py -v`
Expected: FAIL — `autonoma_agents.db` does not exist yet.

- [ ] **Step 3: Write db.py**

```python
# autonoma_agents/db.py
import os
import duckdb

DB_PATH = os.environ.get("AUTONOMA_DB_PATH", "data/autonoma.duckdb")

_conn: duckdb.DuckDBPyConnection | None = None


def get_conn() -> duckdb.DuckDBPyConnection:
    global _conn
    if _conn is None:
        os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
        _conn = duckdb.connect(DB_PATH)
    return _conn


def init_tables() -> None:
    conn = get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS investment_content (
            id VARCHAR PRIMARY KEY,
            content_text VARCHAR NOT NULL,
            content_type VARCHAR NOT NULL,
            ticker VARCHAR,
            speaker VARCHAR,
            source_url VARCHAR,
            metadata JSON,
            created_at TIMESTAMP DEFAULT current_timestamp
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS simulations (
            id VARCHAR PRIMARY KEY,
            content_id VARCHAR NOT NULL,
            consensus_direction VARCHAR NOT NULL,
            consensus_magnitude FLOAT NOT NULL,
            consensus_confidence FLOAT NOT NULL,
            agent_predictions JSON NOT NULL,
            debate_summary VARCHAR,
            debate_rounds_used INTEGER DEFAULT 0,
            dissent JSON,
            created_at TIMESTAMP DEFAULT current_timestamp
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            id VARCHAR PRIMARY KEY,
            simulation_id VARCHAR NOT NULL,
            ticker VARCHAR NOT NULL,
            predicted_direction VARCHAR NOT NULL,
            predicted_confidence FLOAT NOT NULL,
            horizon_days INTEGER NOT NULL,
            actual_pct_change FLOAT,
            outcome_resolved BOOLEAN DEFAULT false,
            prediction_correct BOOLEAN,
            created_at TIMESTAMP DEFAULT current_timestamp,
            resolved_at TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS agent_config (
            id VARCHAR PRIMARY KEY,
            config_key VARCHAR NOT NULL,
            config_value JSON NOT NULL,
            updated_at TIMESTAMP DEFAULT current_timestamp
        )
    """)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd api/autonoma_agents && pytest tests/test_db.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add api/autonoma_agents/autonoma_agents/db.py api/autonoma_agents/tests/
git commit -m "feat(autonoma): DuckDB connection and table initialization"
```

---

### Task 3: Pydantic Schemas

**Files:**
- Create: `api/autonoma_agents/autonoma_agents/schemas.py`

- [ ] **Step 1: Write schemas.py**

All request/response models in one file — no test needed for pure data models.

```python
# autonoma_agents/schemas.py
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
```

- [ ] **Step 2: Verify import works**

Run: `cd api/autonoma_agents && python -c "from autonoma_agents.schemas import AnalyzeRequest, SimulationResponse, AccuracyResponse; print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add api/autonoma_agents/autonoma_agents/schemas.py
git commit -m "feat(autonoma): Pydantic request/response schemas"
```

---

### Task 4: Market Data Service

**Files:**
- Create: `api/autonoma_agents/autonoma_agents/services/market_data.py`
- Create: `api/autonoma_agents/tests/test_market_data.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_market_data.py
from unittest.mock import patch, MagicMock
import pytest


def test_fetch_market_snapshot_returns_data():
    from autonoma_agents.services.market_data import MarketDataService

    mock_ticker = MagicMock()
    mock_hist = MagicMock()
    mock_hist.empty = False
    mock_hist.__len__ = lambda self: 5
    mock_hist.__getitem__ = lambda self, key: {
        "Close": MagicMock(iloc=MagicMock(**{"__getitem__": lambda s, i: 150.0 if i == -1 else 145.0})),
        "High": MagicMock(max=lambda: 155.0),
        "Low": MagicMock(min=lambda: 140.0),
        "Volume": MagicMock(iloc=MagicMock(**{"__getitem__": lambda s, i: 1000000})),
    }[key]
    mock_ticker.history.return_value = mock_hist

    with patch("autonoma_agents.services.market_data.yf.Ticker", return_value=mock_ticker):
        svc = MarketDataService()
        result = svc.fetch_snapshot("AAPL", period="5d")

    assert result["ticker"] == "AAPL"
    assert result["current_price"] == 150.0
    assert result["volume"] == 1000000


def test_fetch_market_snapshot_empty_history_raises():
    from autonoma_agents.services.market_data import MarketDataService

    mock_ticker = MagicMock()
    mock_hist = MagicMock()
    mock_hist.empty = True
    mock_ticker.history.return_value = mock_hist

    with patch("autonoma_agents.services.market_data.yf.Ticker", return_value=mock_ticker):
        svc = MarketDataService()
        with pytest.raises(ValueError, match="No market data"):
            svc.fetch_snapshot("FAKE", period="5d")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd api/autonoma_agents && pytest tests/test_market_data.py -v`
Expected: FAIL — module not found.

- [ ] **Step 3: Write market_data.py**

```python
# autonoma_agents/services/market_data.py
import yfinance as yf


class MarketDataService:
    def fetch_snapshot(self, ticker: str, period: str = "5d") -> dict:
        t = yf.Ticker(ticker)
        hist = t.history(period=period)
        if hist.empty:
            raise ValueError(f"No market data found for {ticker}")

        close = hist["Close"]
        current = float(close.iloc[-1])
        prev = float(close.iloc[0])
        change_pct = round(((current - prev) / prev) * 100, 2)

        return {
            "ticker": ticker.upper(),
            "current_price": round(current, 2),
            "change_pct": change_pct,
            "volume": int(hist["Volume"].iloc[-1]),
            "period_high": round(float(hist["High"].max()), 2),
            "period_low": round(float(hist["Low"].min()), 2),
        }
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd api/autonoma_agents && pytest tests/test_market_data.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add api/autonoma_agents/autonoma_agents/services/market_data.py api/autonoma_agents/tests/test_market_data.py
git commit -m "feat(autonoma): market data service with Yahoo Finance"
```

---

### Task 5: Analyst Agents Service

**Files:**
- Create: `api/autonoma_agents/autonoma_agents/services/analyst_agents.py`
- Create: `api/autonoma_agents/tests/test_analyst_agents.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_analyst_agents.py
import json
from unittest.mock import patch, MagicMock
import pytest


def _mock_claude_response(response_dict: dict) -> MagicMock:
    mock_resp = MagicMock()
    mock_resp.content = [MagicMock(text=json.dumps(response_dict))]
    return mock_resp


def test_run_agent_returns_prediction():
    from autonoma_agents.services.analyst_agents import AnalystAgentsService

    agent_output = {
        "direction": "bullish",
        "magnitude": 2.5,
        "confidence": 0.8,
        "signals": ["strong earnings beat"],
        "reasoning": "Revenue exceeded expectations by 15%",
    }

    with patch("autonoma_agents.services.analyst_agents.client") as mock_client:
        mock_client.messages.create.return_value = _mock_claude_response(agent_output)
        svc = AnalystAgentsService()
        result = svc.run_agent("hawk", "Earnings were very strong this quarter.")

    assert result["direction"] == "bullish"
    assert result["confidence"] == 0.8
    assert result["agent_name"] == "hawk"


def test_run_all_agents_returns_three_predictions():
    from autonoma_agents.services.analyst_agents import AnalystAgentsService

    agent_output = {
        "direction": "bearish",
        "magnitude": 1.0,
        "confidence": 0.6,
        "signals": ["rate hike signal"],
        "reasoning": "Fed tone was hawkish",
    }

    with patch("autonoma_agents.services.analyst_agents.client") as mock_client:
        mock_client.messages.create.return_value = _mock_claude_response(agent_output)
        svc = AnalystAgentsService()
        results = svc.run_all_agents("Fed speech content here.")

    assert len(results) == 3
    agent_names = {r["agent_name"] for r in results}
    assert agent_names == {"hawk", "bull", "contrarian"}


def test_debate_round_calls_claude_for_dissenters():
    from autonoma_agents.services.analyst_agents import AnalystAgentsService

    revised_output = {
        "direction": "bearish",
        "magnitude": 0.5,
        "confidence": 0.5,
        "signals": ["reconsidered"],
        "reasoning": "After seeing majority view, still bearish but less confident",
    }

    with patch("autonoma_agents.services.analyst_agents.client") as mock_client:
        mock_client.messages.create.return_value = _mock_claude_response(revised_output)
        svc = AnalystAgentsService()

        predictions = [
            {"agent_name": "hawk", "direction": "bearish", "magnitude": 2.0, "confidence": 0.8,
             "signals": ["rates"], "reasoning": "hawkish"},
            {"agent_name": "bull", "direction": "bullish", "magnitude": 1.0, "confidence": 0.7,
             "signals": ["growth"], "reasoning": "bullish"},
            {"agent_name": "contrarian", "direction": "bullish", "magnitude": 1.5, "confidence": 0.6,
             "signals": ["contrarian"], "reasoning": "contrarian"},
        ]
        majority_dir = "bullish"
        dissenters = ["hawk"]

        revised = svc.debate_round(
            content="Some content",
            predictions=predictions,
            majority_direction=majority_dir,
            dissenters=dissenters,
        )

    assert len(revised) == 1
    assert revised[0]["agent_name"] == "hawk"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd api/autonoma_agents && pytest tests/test_analyst_agents.py -v`
Expected: FAIL — module not found.

- [ ] **Step 3: Write analyst_agents.py**

```python
# autonoma_agents/services/analyst_agents.py
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from anthropic import Anthropic

client = Anthropic()
MODEL = "claude-haiku-4-5"

AGENT_PERSONAS = {
    "hawk": {
        "name": "hawk",
        "bias": "Hawkish — focused on rates, inflation, and monetary tightening",
        "focus": "Interest rate signals, inflation data, central bank policy, credit conditions",
    },
    "bull": {
        "name": "bull",
        "bias": "Growth optimist — focused on earnings momentum and sector tailwinds",
        "focus": "Revenue growth, margin expansion, sector trends, positive guidance",
    },
    "contrarian": {
        "name": "contrarian",
        "bias": "Challenges consensus — looks for crowded positioning and surprises",
        "focus": "Crowded trades, overlooked risks, sentiment extremes, second-order effects",
    },
}

ANALYSIS_SYSTEM = """You are a financial analyst agent with the following persona:
Name: {name}
Bias: {bias}
Focus areas: {focus}

Analyze the provided content and return your prediction as JSON:
{{
    "direction": "bullish" | "bearish" | "neutral",
    "magnitude": <expected percentage move as float>,
    "confidence": <0.0 to 1.0>,
    "signals": [<list of key signals you identified>],
    "reasoning": "<your analysis reasoning>"
}}

Return ONLY valid JSON, no markdown fencing."""

DEBATE_SYSTEM = """You are the {name} analyst. The majority view is {majority_direction}.
Their reasoning: {majority_reasoning}

You dissented. Reconsider given the majority argument, but hold your ground if warranted.
Return your revised prediction as JSON:
{{
    "direction": "bullish" | "bearish" | "neutral",
    "magnitude": <expected percentage move as float>,
    "confidence": <0.0 to 1.0>,
    "signals": [<list of key signals>],
    "reasoning": "<revised reasoning>"
}}

Return ONLY valid JSON, no markdown fencing."""


class AnalystAgentsService:
    def __init__(self, model: str = MODEL, max_concurrent: int = 3):
        self.model = model
        self.max_concurrent = max_concurrent

    def _chat(self, system: str, user_content: str) -> str:
        response = client.messages.create(
            model=self.model,
            max_tokens=1000,
            temperature=0.7,
            system=system,
            messages=[{"role": "user", "content": user_content}],
        )
        return response.content[0].text

    def run_agent(self, agent_name: str, content: str) -> dict:
        persona = AGENT_PERSONAS[agent_name]
        system = ANALYSIS_SYSTEM.format(**persona)
        raw = self._chat(system, content)
        prediction = json.loads(raw)
        prediction["agent_name"] = agent_name
        return prediction

    def run_all_agents(self, content: str) -> list[dict]:
        results = []
        with ThreadPoolExecutor(max_workers=self.max_concurrent) as executor:
            futures = {
                executor.submit(self.run_agent, name, content): name
                for name in AGENT_PERSONAS
            }
            for future in as_completed(futures):
                results.append(future.result())
        return results

    def debate_round(
        self,
        content: str,
        predictions: list[dict],
        majority_direction: str,
        dissenters: list[str],
    ) -> list[dict]:
        majority_preds = [p for p in predictions if p["agent_name"] not in dissenters]
        majority_reasoning = "; ".join(p["reasoning"] for p in majority_preds)

        revised = []
        with ThreadPoolExecutor(max_workers=self.max_concurrent) as executor:
            futures = {}
            for dissenter_name in dissenters:
                persona = AGENT_PERSONAS[dissenter_name]
                system = DEBATE_SYSTEM.format(
                    name=persona["name"],
                    majority_direction=majority_direction,
                    majority_reasoning=majority_reasoning,
                )
                futures[executor.submit(self._chat, system, content)] = dissenter_name

            for future in as_completed(futures):
                name = futures[future]
                raw = future.result()
                pred = json.loads(raw)
                pred["agent_name"] = name
                revised.append(pred)

        return revised
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd api/autonoma_agents && pytest tests/test_analyst_agents.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add api/autonoma_agents/autonoma_agents/services/analyst_agents.py api/autonoma_agents/tests/test_analyst_agents.py
git commit -m "feat(autonoma): analyst agents service with 3 personas and debate"
```

---

### Task 6: Simulation Engine Service

**Files:**
- Create: `api/autonoma_agents/autonoma_agents/services/simulation_engine.py`
- Create: `api/autonoma_agents/tests/test_simulation_engine.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_simulation_engine.py
import pytest


def test_compute_consensus_bullish_majority():
    from autonoma_agents.services.simulation_engine import SimulationEngine

    predictions = [
        {"agent_name": "hawk", "direction": "bullish", "magnitude": 2.0, "confidence": 0.8,
         "signals": [], "reasoning": ""},
        {"agent_name": "bull", "direction": "bullish", "magnitude": 3.0, "confidence": 0.9,
         "signals": [], "reasoning": ""},
        {"agent_name": "contrarian", "direction": "bearish", "magnitude": 1.0, "confidence": 0.5,
         "signals": [], "reasoning": ""},
    ]

    engine = SimulationEngine()
    consensus = engine.compute_consensus(predictions)

    assert consensus["direction"] == "bullish"
    assert consensus["confidence"] > 0.5
    assert isinstance(consensus["magnitude"], float)


def test_detect_disagreement_high_dissent():
    from autonoma_agents.services.simulation_engine import SimulationEngine

    predictions = [
        {"agent_name": "hawk", "direction": "bearish", "magnitude": 2.0, "confidence": 0.8,
         "signals": [], "reasoning": ""},
        {"agent_name": "bull", "direction": "bullish", "magnitude": 3.0, "confidence": 0.9,
         "signals": [], "reasoning": ""},
        {"agent_name": "contrarian", "direction": "bearish", "magnitude": 1.0, "confidence": 0.7,
         "signals": [], "reasoning": ""},
    ]

    engine = SimulationEngine()
    disagreement, majority_dir, dissenters = engine.detect_disagreement(predictions)

    assert disagreement > 0.3
    assert majority_dir == "bearish"
    assert "bull" in dissenters


def test_detect_disagreement_low_dissent():
    from autonoma_agents.services.simulation_engine import SimulationEngine

    predictions = [
        {"agent_name": "hawk", "direction": "bullish", "magnitude": 2.0, "confidence": 0.8,
         "signals": [], "reasoning": ""},
        {"agent_name": "bull", "direction": "bullish", "magnitude": 3.0, "confidence": 0.9,
         "signals": [], "reasoning": ""},
        {"agent_name": "contrarian", "direction": "bullish", "magnitude": 1.0, "confidence": 0.6,
         "signals": [], "reasoning": ""},
    ]

    engine = SimulationEngine()
    disagreement, majority_dir, dissenters = engine.detect_disagreement(predictions)

    assert disagreement <= 0.3
    assert majority_dir == "bullish"
    assert dissenters == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd api/autonoma_agents && pytest tests/test_simulation_engine.py -v`
Expected: FAIL — module not found.

- [ ] **Step 3: Write simulation_engine.py**

```python
# autonoma_agents/services/simulation_engine.py
from collections import Counter


class SimulationEngine:
    def compute_consensus(self, predictions: list[dict]) -> dict:
        directions = [p["direction"] for p in predictions]
        counts = Counter(directions)
        majority_dir = counts.most_common(1)[0][0]

        aligned = [p for p in predictions if p["direction"] == majority_dir]
        total_conf = sum(p["confidence"] for p in predictions)

        weighted_magnitude = sum(
            p["magnitude"] * p["confidence"] for p in aligned
        ) / sum(p["confidence"] for p in aligned) if aligned else 0.0

        weighted_confidence = sum(
            p["confidence"] for p in aligned
        ) / total_conf if total_conf > 0 else 0.0

        return {
            "direction": majority_dir,
            "magnitude": round(weighted_magnitude, 2),
            "confidence": round(weighted_confidence, 2),
        }

    def detect_disagreement(
        self, predictions: list[dict]
    ) -> tuple[float, str, list[str]]:
        directions = [p["direction"] for p in predictions]
        counts = Counter(directions)
        majority_dir = counts.most_common(1)[0][0]

        minority_count = sum(
            1 for d in directions if d != majority_dir
        )
        disagreement = minority_count / len(directions)

        dissenters = []
        if disagreement > 0.3:
            dissenters = [
                p["agent_name"] for p in predictions
                if p["direction"] != majority_dir
            ]

        return disagreement, majority_dir, dissenters

    def merge_revised_predictions(
        self, original: list[dict], revised: list[dict]
    ) -> list[dict]:
        revised_map = {r["agent_name"]: r for r in revised}
        return [
            revised_map.get(p["agent_name"], p) for p in original
        ]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd api/autonoma_agents && pytest tests/test_simulation_engine.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add api/autonoma_agents/autonoma_agents/services/simulation_engine.py api/autonoma_agents/tests/test_simulation_engine.py
git commit -m "feat(autonoma): simulation engine with consensus and disagreement detection"
```

---

### Task 7: App Entry Point + Health Endpoint

**Files:**
- Create: `api/autonoma_agents/autonoma_agents/app.py`
- Create: `api/autonoma_agents/tests/test_app.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_app.py
import os
import pytest
from unittest.mock import patch


@pytest.fixture
def client(tmp_path):
    os.environ["AUTONOMA_DB_PATH"] = str(tmp_path / "test.duckdb")
    # Reload db module to pick up test path
    import importlib
    import autonoma_agents.db as db_mod
    importlib.reload(db_mod)

    from autonoma_agents.app import app
    from fastapi.testclient import TestClient
    return TestClient(app)


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "autonoma-agents"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd api/autonoma_agents && pytest tests/test_app.py -v`
Expected: FAIL — `autonoma_agents.app` not found.

- [ ] **Step 3: Write app.py**

```python
# autonoma_agents/app.py
from contextlib import asynccontextmanager
from fastapi import FastAPI
from autonoma_agents.db import init_tables
from autonoma_agents.routers.analysis import router as analysis_router
from autonoma_agents.routers.simulation import router as simulation_router
from autonoma_agents.routers.outcomes import router as outcomes_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_tables()
    yield


app = FastAPI(
    title="Autonoma Agents API",
    description="Multi-agent investment analysis with simulation and outcome tracking",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(analysis_router)
app.include_router(simulation_router)
app.include_router(outcomes_router)


@app.get("/health")
def health():
    return {"status": "healthy", "service": "autonoma-agents"}
```

Note: The routers don't exist yet — create stubs in the next step so the app module loads.

- [ ] **Step 4: Create stub routers so app.py imports succeed**

```python
# autonoma_agents/routers/analysis.py
from fastapi import APIRouter
router = APIRouter(prefix="/analysis", tags=["analysis"])
```

```python
# autonoma_agents/routers/simulation.py
from fastapi import APIRouter
router = APIRouter(prefix="/simulation", tags=["simulation"])
```

```python
# autonoma_agents/routers/outcomes.py
from fastapi import APIRouter
router = APIRouter(prefix="/outcomes", tags=["outcomes"])
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd api/autonoma_agents && pytest tests/test_app.py -v`
Expected: 1 passed

- [ ] **Step 6: Commit**

```bash
git add api/autonoma_agents/autonoma_agents/app.py api/autonoma_agents/autonoma_agents/routers/ api/autonoma_agents/tests/test_app.py
git commit -m "feat(autonoma): FastAPI app with lifespan, health endpoint, stub routers"
```

---

### Task 8: Analysis Router

**Files:**
- Modify: `api/autonoma_agents/autonoma_agents/routers/analysis.py` (replace stub)
- Create: `api/autonoma_agents/tests/test_analysis_router.py`

- [ ] **Step 1: Write the failing test**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd api/autonoma_agents && pytest tests/test_analysis_router.py -v`
Expected: FAIL — endpoints return 404 (stubs have no routes).

- [ ] **Step 3: Write analysis.py router**

```python
# autonoma_agents/routers/analysis.py
import uuid
import json
from fastapi import APIRouter, HTTPException
from anthropic import Anthropic
from autonoma_agents.db import get_conn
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


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze(req: AnalyzeRequest):
    content_id = str(uuid.uuid4())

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
    result = json.loads(response.content[0].text)

    return AnalyzeResponse(
        content_id=content_id,
        summary=result["summary"],
        key_signals=result["key_signals"],
    )


@router.post("/ingest-market-data", response_model=MarketDataResponse)
def ingest_market_data(req: IngestMarketDataRequest):
    data = market_service.fetch_snapshot(req.ticker, req.period)
    return MarketDataResponse(**data)


@router.get("/market-snapshot/{ticker}", response_model=MarketDataResponse)
def market_snapshot(ticker: str):
    data = market_service.fetch_snapshot(ticker)
    return MarketDataResponse(**data)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd api/autonoma_agents && pytest tests/test_analysis_router.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add api/autonoma_agents/autonoma_agents/routers/analysis.py api/autonoma_agents/tests/test_analysis_router.py
git commit -m "feat(autonoma): analysis router with /analyze, /ingest-market-data, /market-snapshot"
```

---

### Task 9: Simulation Router

**Files:**
- Modify: `api/autonoma_agents/autonoma_agents/routers/simulation.py` (replace stub)
- Create: `api/autonoma_agents/tests/test_simulation_router.py`

- [ ] **Step 1: Write the failing test**

```python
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
    db_mod.init_tables()

    from autonoma_agents.app import app
    from fastapi.testclient import TestClient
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd api/autonoma_agents && pytest tests/test_simulation_router.py -v`
Expected: FAIL — endpoints return 404.

- [ ] **Step 3: Write simulation.py router**

```python
# autonoma_agents/routers/simulation.py
import uuid
import json
from fastapi import APIRouter, HTTPException
from autonoma_agents.db import get_conn
from autonoma_agents.schemas import (
    SimulateRequest, SimulationResponse, SimulationListItem, AgentPrediction,
)
from autonoma_agents.services.analyst_agents import AnalystAgentsService
from autonoma_agents.services.simulation_engine import SimulationEngine

router = APIRouter(prefix="/simulation", tags=["simulation"])
agents_service = AnalystAgentsService()
engine = SimulationEngine()

DISAGREEMENT_THRESHOLD = 0.3


@router.post("/simulate", response_model=SimulationResponse)
def simulate(req: SimulateRequest):
    conn = get_conn()

    # Fetch content
    row = conn.execute(
        "SELECT content_text, ticker FROM investment_content WHERE id = ?",
        [req.content_id],
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Content not found")

    content_text, ticker = row

    # Run agents
    predictions = agents_service.run_all_agents(content_text)

    # Detect disagreement and debate if needed
    disagreement, majority_dir, dissenters = engine.detect_disagreement(predictions)
    debate_summary = None
    debate_rounds = 0

    if disagreement > DISAGREEMENT_THRESHOLD and dissenters:
        # Round 1: dissenters see majority reasoning
        revised_r1 = agents_service.debate_round(content_text, predictions, majority_dir, dissenters)
        predictions = engine.merge_revised_predictions(predictions, revised_r1)
        debate_rounds = 1

        # Round 2: check if still disagreement
        disagreement2, majority_dir2, dissenters2 = engine.detect_disagreement(predictions)
        if disagreement2 > DISAGREEMENT_THRESHOLD and dissenters2:
            # Majority sees counter-arguments — run all non-dissenters with dissenter reasoning
            non_dissenters = [p["agent_name"] for p in predictions if p["agent_name"] not in dissenters2]
            revised_r2 = agents_service.debate_round(content_text, predictions, dissenters2[0], non_dissenters)
            predictions = engine.merge_revised_predictions(predictions, revised_r2)
            debate_rounds = 2

        debate_summary = f"Debate triggered (disagreement={disagreement:.2f}). {debate_rounds} round(s) completed."

    # Compute consensus
    consensus = engine.compute_consensus(predictions)

    # Store simulation
    sim_id = str(uuid.uuid4())
    dissent_names = [p["agent_name"] for p in predictions if p["direction"] != consensus["direction"]]
    conn.execute(
        """INSERT INTO simulations
           (id, content_id, consensus_direction, consensus_magnitude, consensus_confidence,
            agent_predictions, debate_summary, debate_rounds_used, dissent)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [sim_id, req.content_id, consensus["direction"], consensus["magnitude"],
         consensus["confidence"], json.dumps(predictions), debate_summary,
         debate_rounds, json.dumps(dissent_names)],
    )

    # Store prediction if ticker is available
    if ticker:
        pred_id = str(uuid.uuid4())
        direction_map = {"bullish": "up", "bearish": "down", "neutral": "neutral"}
        conn.execute(
            """INSERT INTO predictions
               (id, simulation_id, ticker, predicted_direction, predicted_confidence, horizon_days)
               VALUES (?, ?, ?, ?, ?, ?)""",
            [pred_id, sim_id, ticker, direction_map.get(consensus["direction"], "neutral"),
             consensus["confidence"], req.horizon_days],
        )

    return SimulationResponse(
        id=sim_id,
        content_id=req.content_id,
        consensus_direction=consensus["direction"],
        consensus_magnitude=consensus["magnitude"],
        consensus_confidence=consensus["confidence"],
        agent_predictions=[AgentPrediction(**p) for p in predictions],
        debate_summary=debate_summary,
        debate_rounds_used=debate_rounds,
        created_at=conn.execute(
            "SELECT created_at FROM simulations WHERE id = ?", [sim_id]
        ).fetchone()[0].isoformat() if conn.execute(
            "SELECT created_at FROM simulations WHERE id = ?", [sim_id]
        ).fetchone() else "",
    )


@router.get("/simulations", response_model=list[SimulationListItem])
def list_simulations():
    conn = get_conn()
    rows = conn.execute(
        """SELECT id, content_id, consensus_direction, consensus_confidence,
                  debate_rounds_used, created_at
           FROM simulations ORDER BY created_at DESC"""
    ).fetchall()
    return [
        SimulationListItem(
            id=r[0], content_id=r[1], consensus_direction=r[2],
            consensus_confidence=r[3], debate_rounds_used=r[4],
            created_at=r[5].isoformat() if r[5] else "",
        )
        for r in rows
    ]


@router.get("/simulations/{sim_id}", response_model=SimulationResponse)
def get_simulation(sim_id: str):
    conn = get_conn()
    row = conn.execute(
        """SELECT id, content_id, consensus_direction, consensus_magnitude,
                  consensus_confidence, agent_predictions, debate_summary,
                  debate_rounds_used, created_at
           FROM simulations WHERE id = ?""",
        [sim_id],
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Simulation not found")

    preds = json.loads(row[5]) if isinstance(row[5], str) else row[5]
    return SimulationResponse(
        id=row[0], content_id=row[1], consensus_direction=row[2],
        consensus_magnitude=row[3], consensus_confidence=row[4],
        agent_predictions=[AgentPrediction(**p) for p in preds],
        debate_summary=row[6], debate_rounds_used=row[7],
        created_at=row[8].isoformat() if row[8] else "",
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd api/autonoma_agents && pytest tests/test_simulation_router.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add api/autonoma_agents/autonoma_agents/routers/simulation.py api/autonoma_agents/tests/test_simulation_router.py
git commit -m "feat(autonoma): simulation router with /simulate, list, and detail endpoints"
```

---

### Task 10: Outcomes Router

**Files:**
- Modify: `api/autonoma_agents/autonoma_agents/routers/outcomes.py` (replace stub)
- Create: `api/autonoma_agents/tests/test_outcomes_router.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_outcomes_router.py
import os
import uuid
import pytest


@pytest.fixture
def client(tmp_path):
    os.environ["AUTONOMA_DB_PATH"] = str(tmp_path / "test.duckdb")
    import importlib
    import autonoma_agents.db as db_mod
    importlib.reload(db_mod)
    db_mod.init_tables()

    from autonoma_agents.app import app
    from fastapi.testclient import TestClient
    return TestClient(app)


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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd api/autonoma_agents && pytest tests/test_outcomes_router.py -v`
Expected: FAIL — endpoints return 404.

- [ ] **Step 3: Write outcomes.py router**

```python
# autonoma_agents/routers/outcomes.py
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from autonoma_agents.db import get_conn
from autonoma_agents.schemas import (
    ResolveRequest, PredictionRecord, AccuracyResponse,
)

router = APIRouter(prefix="/outcomes", tags=["outcomes"])


def _check_prediction_correct(predicted_direction: str, actual_pct_change: float) -> bool:
    if predicted_direction == "up":
        return actual_pct_change > 0
    elif predicted_direction == "down":
        return actual_pct_change < 0
    else:  # neutral
        return abs(actual_pct_change) < 1.0


@router.post("/predictions/{pred_id}/resolve", response_model=PredictionRecord)
def resolve_prediction(pred_id: str, req: ResolveRequest):
    conn = get_conn()
    row = conn.execute(
        "SELECT predicted_direction FROM predictions WHERE id = ?", [pred_id]
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Prediction not found")

    predicted_direction = row[0]
    correct = _check_prediction_correct(predicted_direction, req.actual_pct_change)
    now = datetime.now(timezone.utc)

    conn.execute(
        """UPDATE predictions
           SET actual_pct_change = ?, outcome_resolved = true,
               prediction_correct = ?, resolved_at = ?
           WHERE id = ?""",
        [req.actual_pct_change, correct, now, pred_id],
    )

    return _fetch_prediction(pred_id)


@router.get("/predictions", response_model=list[PredictionRecord])
def list_predictions():
    conn = get_conn()
    rows = conn.execute(
        """SELECT id, simulation_id, ticker, predicted_direction, predicted_confidence,
                  horizon_days, actual_pct_change, outcome_resolved, prediction_correct,
                  created_at, resolved_at
           FROM predictions ORDER BY created_at DESC"""
    ).fetchall()
    return [_row_to_prediction(r) for r in rows]


@router.get("/accuracy", response_model=AccuracyResponse)
def accuracy():
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]
    resolved = conn.execute("SELECT COUNT(*) FROM predictions WHERE outcome_resolved = true").fetchone()[0]
    correct = conn.execute("SELECT COUNT(*) FROM predictions WHERE prediction_correct = true").fetchone()[0]
    incorrect = resolved - correct
    pending = total - resolved

    accuracy_pct = round((correct / resolved) * 100, 1) if resolved > 0 else None

    return AccuracyResponse(
        total_predictions=total,
        resolved=resolved,
        pending=pending,
        correct=correct,
        incorrect=incorrect,
        accuracy_pct=accuracy_pct,
    )


def _fetch_prediction(pred_id: str) -> PredictionRecord:
    conn = get_conn()
    row = conn.execute(
        """SELECT id, simulation_id, ticker, predicted_direction, predicted_confidence,
                  horizon_days, actual_pct_change, outcome_resolved, prediction_correct,
                  created_at, resolved_at
           FROM predictions WHERE id = ?""",
        [pred_id],
    ).fetchone()
    return _row_to_prediction(row)


def _row_to_prediction(r) -> PredictionRecord:
    return PredictionRecord(
        id=r[0], simulation_id=r[1], ticker=r[2], predicted_direction=r[3],
        predicted_confidence=r[4], horizon_days=r[5], actual_pct_change=r[6],
        outcome_resolved=r[7], prediction_correct=r[8],
        created_at=r[9].isoformat() if r[9] else "",
        resolved_at=r[10].isoformat() if r[10] else None,
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd api/autonoma_agents && pytest tests/test_outcomes_router.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add api/autonoma_agents/autonoma_agents/routers/outcomes.py api/autonoma_agents/tests/test_outcomes_router.py
git commit -m "feat(autonoma): outcomes router with resolve, accuracy, and list endpoints"
```

---

### Task 11: Docker Compose Integration

**Files:**
- Modify: `docker-compose.yml`

- [ ] **Step 1: Add autonoma-agents service to docker-compose.yml**

Add the following service block after `prompt-helper` (before `mcp-gateway`):

```yaml
  autonoma-agents:
    build:
      context: .
      dockerfile: api/autonoma_agents/Dockerfile
    environment:
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
    ports:
      - "8003:8003"
    volumes:
      - autonoma_data:/app/data
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8003/health')"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
```

- [ ] **Step 2: Update mcp-gateway SERVICE_URLS**

Change the `SERVICE_URLS` line in the `mcp-gateway` service from:
```yaml
      SERVICE_URLS: http://prompt-evaluator:8001,http://prompt-helper:8002
```
to:
```yaml
      SERVICE_URLS: http://prompt-evaluator:8001,http://prompt-helper:8002,http://autonoma-agents:8003
```

- [ ] **Step 3: Add autonoma-agents to mcp-gateway depends_on**

Add to `mcp-gateway.depends_on`:
```yaml
      autonoma-agents:
        condition: service_healthy
```

- [ ] **Step 4: Add autonoma_data volume**

Add to the `volumes:` section at the bottom:
```yaml
  autonoma_data:
```

- [ ] **Step 5: Validate docker-compose syntax**

Run: `docker compose config --quiet`
Expected: no errors

- [ ] **Step 6: Commit**

```bash
git add docker-compose.yml
git commit -m "feat(autonoma): add autonoma-agents to docker-compose with MCP Gateway registration"
```

---

### Task 12: Full Integration Test

**Files:**
- Create: `api/autonoma_agents/tests/test_integration.py`

- [ ] **Step 1: Write integration test that exercises the full flow**

```python
# tests/test_integration.py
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
    return TestClient(app)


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
    agent_output = json.dumps({
        "direction": "bullish",
        "magnitude": 1.5,
        "confidence": 0.75,
        "signals": ["rate pause"],
        "reasoning": "Dovish Fed supports equities",
    })

    with patch("autonoma_agents.services.analyst_agents.client") as mock_claude:
        mock_claude.messages.create.return_value = _mock_claude(agent_output)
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
```

- [ ] **Step 2: Run the full test suite**

Run: `cd api/autonoma_agents && pytest tests/ -v`
Expected: All tests pass

- [ ] **Step 3: Commit**

```bash
git add api/autonoma_agents/tests/test_integration.py
git commit -m "test(autonoma): full integration test for analyze → simulate → resolve flow"
```

---

### Task 13: Docker Build Verification

- [ ] **Step 1: Build the autonoma-agents image**

Run: `docker compose build autonoma-agents`
Expected: Builds successfully.

- [ ] **Step 2: Verify full stack starts**

Run: `docker compose up -d --build && docker compose ps`
Expected: All services healthy, including `autonoma-agents` on port 8003.

- [ ] **Step 3: Verify health endpoint**

Run: `curl -s http://localhost:8003/health | python -m json.tool`
Expected: `{"status": "healthy", "service": "autonoma-agents"}`

- [ ] **Step 4: Verify MCP Gateway discovers the service**

Run: `curl -s http://localhost:8101/health | python -m json.tool`
Check that the gateway lists `autonoma-agents` tools in its OpenAPI discovery.

- [ ] **Step 5: Commit any fixes if needed**

Only commit if build/startup required adjustments.
