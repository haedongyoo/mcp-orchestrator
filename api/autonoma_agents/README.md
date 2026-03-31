# Autonoma Agents Service

Multi-agent investment analysis service that runs 3 AI analyst personas against financial content, produces consensus predictions through structured debate, and tracks prediction accuracy over time.

Part of the [mcp-orchestrator](../../README.md) platform. Auto-discovered by the MCP Gateway and accessible through Claude Desktop.

---

## Overview

Autonoma Agents simulates an investment research desk with three AI analysts, each with a distinct perspective:

| Agent | Bias | Focus |
|-------|------|-------|
| **hawk** | Hawkish — rates and inflation | Rate signals, inflation data, central bank policy, credit conditions |
| **bull** | Growth optimist | Revenue growth, margin expansion, sector trends, positive guidance |
| **contrarian** | Challenges consensus | Crowded trades, overlooked risks, sentiment extremes, second-order effects |

Each agent independently analyzes content via Claude API calls, then the system aggregates their views into a consensus. When agents disagree significantly (>30% dissent), a structured debate is triggered where dissenting agents reconsider after seeing the majority reasoning.

## Architecture

```
Claude Desktop
    |
    v
MCP Gateway (:8100)  ──auto-discovers via OpenAPI──>  autonoma-agents (:8003)
                                                            |
                                                    ┌───────┼───────┐
                                                    v       v       v
                                                Analysis Simulation Outcomes
                                                Router   Router     Router
                                                    |       |         |
                                                    v       v         v
                                              Anthropic  Simulation  DuckDB
                                              Claude API  Engine     Queries
                                                    |
                                                    v
                                              Yahoo Finance
                                              (market data)
```

**Storage:** Embedded DuckDB at `data/autonoma.duckdb` (no PostgreSQL dependency).
**LLM:** Anthropic SDK with `claude-haiku-4-5` (fast, cheap for prototype).
**Port:** 8003

## User Flow

The typical usage flow through Claude Desktop:

```
1. ANALYZE    ──>  Ingest content (earnings call, Fed speech, news article)
                   Returns: content_id, summary, key_signals

2. SIMULATE   ──>  Run 3 agents against the analyzed content
                   Returns: per-agent predictions, consensus, debate summary

3. TRACK      ──>  List predictions, check simulation details

4. RESOLVE    ──>  Record actual market outcome when known
                   Returns: whether prediction was correct

5. ACCURACY   ──>  View overall prediction accuracy stats
```

**Important:** The `content_id` returned by step 1 is required for step 2. Content must be analyzed before it can be simulated.

---

## API Reference

### Analysis Endpoints

#### `POST /analysis/analyze`

Ingest investment content and generate an AI summary with key signals.

**Request:**
```json
{
    "content_text": "Apple reported Q2 revenue of $94.8 billion, up 5% YoY...",
    "content_type": "earnings_call",
    "ticker": "AAPL",
    "speaker": "Tim Cook",
    "source_url": "https://example.com/transcript",
    "metadata": {"quarter": "Q2 2026"}
}
```

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `content_text` | string | yes | — | The raw text to analyze |
| `content_type` | string | no | `"news"` | One of: `earnings_call`, `fed_speech`, `news`, `research_note` |
| `ticker` | string | no | null | Stock ticker (enables automatic prediction creation during simulation) |
| `speaker` | string | no | null | Speaker name |
| `source_url` | string | no | null | Source URL |
| `metadata` | object | no | null | Arbitrary key-value metadata |

**Response:**
```json
{
    "content_id": "a1b2c3d4-...",
    "summary": "Apple reported a strong Q2 with revenue up 5% YoY...",
    "key_signals": ["revenue beat", "services all-time high", "$100B buyback"]
}
```

#### `POST /analysis/ingest-market-data`

Fetch market data for a ticker from Yahoo Finance.

**Request:**
```json
{
    "ticker": "AAPL",
    "period": "5d"
}
```

**Response:**
```json
{
    "ticker": "AAPL",
    "current_price": 195.50,
    "change_pct": 2.35,
    "volume": 54000000,
    "period_high": 198.20,
    "period_low": 190.10
}
```

#### `GET /analysis/market-snapshot/{ticker}`

Quick market snapshot for a ticker (defaults to 5-day period).

**Response:** Same as `ingest-market-data`.

---

### Simulation Endpoints

#### `POST /simulation/simulate`

Run all 3 analyst agents against previously analyzed content. If the content has a `ticker`, a prediction record is automatically created.

**Request:**
```json
{
    "content_id": "a1b2c3d4-...",
    "horizon_days": 5
}
```

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `content_id` | string | yes | — | UUID from `/analysis/analyze` response |
| `horizon_days` | int | no | `5` | Prediction horizon: 1, 5, or 14 days |

**Response:**
```json
{
    "id": "sim-uuid-...",
    "content_id": "a1b2c3d4-...",
    "consensus_direction": "bullish",
    "consensus_magnitude": 2.45,
    "consensus_confidence": 0.77,
    "agent_predictions": [
        {
            "agent_name": "hawk",
            "direction": "bullish",
            "magnitude": 1.5,
            "confidence": 0.7,
            "signals": ["rate pause likely", "dovish language"],
            "reasoning": "Fed tone suggests accommodation..."
        },
        {
            "agent_name": "bull",
            "direction": "bullish",
            "magnitude": 3.0,
            "confidence": 0.85,
            "signals": ["revenue beat", "buyback program"],
            "reasoning": "Strong fundamentals with capital return..."
        },
        {
            "agent_name": "contrarian",
            "direction": "bearish",
            "magnitude": 1.0,
            "confidence": 0.5,
            "signals": ["crowded long", "valuation stretched"],
            "reasoning": "Consensus is too bullish, positioning risk..."
        }
    ],
    "debate_summary": "Debate triggered (disagreement=0.33). 1 round(s) completed.",
    "debate_rounds_used": 1,
    "created_at": "2026-03-30T22:45:00"
}
```

#### `GET /simulation/simulations`

List all past simulations (newest first).

**Response:** Array of `SimulationListItem`:
```json
[
    {
        "id": "sim-uuid-...",
        "content_id": "a1b2c3d4-...",
        "consensus_direction": "bullish",
        "consensus_confidence": 0.77,
        "debate_rounds_used": 1,
        "created_at": "2026-03-30T22:45:00"
    }
]
```

#### `GET /simulation/simulations/{sim_id}`

Get full simulation detail including all agent predictions and debate summary.

**Response:** Same as `POST /simulation/simulate` response.

---

### Outcome Tracking Endpoints

#### `POST /outcomes/predictions/{pred_id}/resolve`

Record the actual market outcome for a prediction.

**Request:**
```json
{
    "actual_pct_change": 3.2
}
```

Correctness is determined automatically:
- Direction `up` is correct if `actual_pct_change > 0`
- Direction `down` is correct if `actual_pct_change < 0`
- Direction `neutral` is correct if `abs(actual_pct_change) < 1.0`

**Response:** The updated `PredictionRecord` with `outcome_resolved: true` and `prediction_correct` set.

#### `GET /outcomes/predictions`

List all predictions (newest first).

**Response:**
```json
[
    {
        "id": "pred-uuid-...",
        "simulation_id": "sim-uuid-...",
        "ticker": "AAPL",
        "predicted_direction": "up",
        "predicted_confidence": 0.77,
        "horizon_days": 5,
        "actual_pct_change": 3.2,
        "outcome_resolved": true,
        "prediction_correct": true,
        "created_at": "2026-03-30T22:45:00",
        "resolved_at": "2026-04-04T15:30:00"
    }
]
```

#### `GET /outcomes/accuracy`

Aggregate prediction accuracy statistics.

**Response:**
```json
{
    "total_predictions": 12,
    "resolved": 8,
    "pending": 4,
    "correct": 6,
    "incorrect": 2,
    "accuracy_pct": 75.0
}
```

---

## Multi-Agent Simulation Flow

Detailed flow of what happens when `/simulation/simulate` is called:

```
                        POST /simulate
                             |
                    ┌────────┴────────┐
                    v                 v
              Fetch content     Validate content_id
              from DuckDB       exists (404 if not)
                    |
                    v
         ┌──── Run 3 agents concurrently ────┐
         |         (ThreadPoolExecutor)       |
         v              v              v
       hawk            bull         contrarian
     (Claude API)   (Claude API)   (Claude API)
         |              |              |
         v              v              v
    {direction,    {direction,    {direction,
     magnitude,     magnitude,     magnitude,
     confidence,    confidence,    confidence,
     signals,       signals,       signals,
     reasoning}     reasoning}     reasoning}
         |              |              |
         └──────────────┼──────────────┘
                        v
              Detect disagreement
              (minority / total agents)
                        |
                ┌───────┴───────┐
                v               v
         disagreement       disagreement
           <= 0.3              > 0.3
                |               |
                |          DEBATE ROUND 1:
                |          Dissenters see majority
                |          reasoning, reconsider
                |               |
                |          Still disagree?
                |          ┌────┴────┐
                |          no       yes
                |          |         |
                |          |    DEBATE ROUND 2:
                |          |    Majority sees counter-
                |          |    arguments, reconsider
                |          |         |
                └──────────┼─────────┘
                           v
                   Compute consensus
                   (weighted by confidence)
                           |
                  ┌────────┴────────┐
                  v                 v
            Store simulation   Create prediction
            in DuckDB          (if ticker present)
                  |
                  v
            Return response
```

### Consensus Calculation

- **Direction:** Majority vote among the 3 agents
- **Magnitude:** Confidence-weighted average of aligned agents' magnitudes
- **Confidence:** Sum of aligned agents' confidence / total confidence

### Debate Mechanics

- **Threshold:** Disagreement > 0.3 (i.e., at least 2 of 3 agents disagree with the majority)
- **Round 1:** Dissenting agents receive the majority's reasoning and reconsider their position
- **Round 2:** If disagreement persists, majority agents see the counter-arguments
- **Maximum:** 2 debate rounds

---

## Data Storage

Embedded DuckDB at `data/autonoma.duckdb`. Tables are created automatically on startup via `init_tables()`.

### Tables

#### `investment_content`
Stores ingested text content (earnings calls, speeches, articles).

| Column | Type | Notes |
|--------|------|-------|
| id | VARCHAR PK | UUID |
| content_text | VARCHAR | The raw text |
| content_type | VARCHAR | `earnings_call`, `fed_speech`, `news`, `research_note` |
| ticker | VARCHAR | Nullable |
| speaker | VARCHAR | Nullable |
| source_url | VARCHAR | Nullable |
| metadata | JSON | Arbitrary key-value pairs |
| created_at | TIMESTAMP | Auto-set |

#### `simulations`
Stores simulation results including all agent predictions and debate output.

| Column | Type | Notes |
|--------|------|-------|
| id | VARCHAR PK | UUID |
| content_id | VARCHAR FK | References `investment_content.id` |
| consensus_direction | VARCHAR | `bullish`, `bearish`, or `neutral` |
| consensus_magnitude | FLOAT | Expected % move |
| consensus_confidence | FLOAT | 0.0 to 1.0 |
| agent_predictions | JSON | Array of all agent outputs |
| debate_summary | VARCHAR | Nullable — set if debate occurred |
| debate_rounds_used | INTEGER | 0, 1, or 2 |
| dissent | JSON | Array of dissenting agent names |
| created_at | TIMESTAMP | Auto-set |

#### `predictions`
Tracks predictions and their outcomes.

| Column | Type | Notes |
|--------|------|-------|
| id | VARCHAR PK | UUID |
| simulation_id | VARCHAR FK | References `simulations.id` |
| ticker | VARCHAR | Stock ticker |
| predicted_direction | VARCHAR | `up`, `down`, or `neutral` |
| predicted_confidence | FLOAT | 0.0 to 1.0 |
| horizon_days | INTEGER | 1, 5, or 14 |
| actual_pct_change | DOUBLE | Nullable — filled on resolve |
| outcome_resolved | BOOLEAN | Default false |
| prediction_correct | BOOLEAN | Nullable — set on resolve |
| created_at | TIMESTAMP | Auto-set |
| resolved_at | TIMESTAMP | Nullable — set on resolve |

#### `agent_config`
Stores configuration blobs (reserved for future use).

| Column | Type | Notes |
|--------|------|-------|
| id | VARCHAR PK | UUID |
| config_key | VARCHAR | e.g., `simulation_config` |
| config_value | JSON | Full config blob |
| updated_at | TIMESTAMP | Auto-set |

---

## Service Structure

```
api/autonoma_agents/
├── Dockerfile                          # Python 3.12-slim, port 8003
├── pyproject.toml                      # Dependencies: fastapi, anthropic, duckdb, yfinance
├── README.md                           # This file
├── autonoma_agents/
│   ├── __init__.py
│   ├── app.py                          # FastAPI app, lifespan (DB init), /health
│   ├── db.py                           # DuckDB connection singleton + table creation
│   ├── schemas.py                      # All Pydantic request/response models
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── analysis.py                 # /analyze, /ingest-market-data, /market-snapshot
│   │   ├── simulation.py              # /simulate, /simulations, /simulations/{id}
│   │   └── outcomes.py                # /predictions, /predictions/{id}/resolve, /accuracy
│   └── services/
│       ├── __init__.py
│       ├── analyst_agents.py           # 3 agent personas, Claude API calls, debate rounds
│       ├── simulation_engine.py        # Consensus, disagreement detection, prediction merge
│       └── market_data.py              # Yahoo Finance wrapper
└── tests/
    ├── __init__.py
    ├── test_app.py                     # Health endpoint
    ├── test_db.py                      # Table creation, connection
    ├── test_analyst_agents.py          # Agent personas, debate
    ├── test_simulation_engine.py       # Consensus, disagreement
    ├── test_market_data.py             # Yahoo Finance mock
    ├── test_analysis_router.py         # Analysis endpoints
    ├── test_simulation_router.py       # Simulation endpoints
    ├── test_outcomes_router.py         # Outcome endpoints
    └── test_integration.py             # Full flow: analyze -> simulate -> resolve
```

### Service Layer

| Service | File | Responsibility |
|---------|------|----------------|
| `AnalystAgentsService` | `services/analyst_agents.py` | Runs 3 agent personas concurrently via Claude API. Handles debate rounds. |
| `SimulationEngine` | `services/simulation_engine.py` | Pure logic — consensus calculation, disagreement detection, prediction merging. No LLM calls. |
| `MarketDataService` | `services/market_data.py` | Yahoo Finance wrapper. Fetches price, volume, change for a ticker. |

### Router Layer

| Router | Prefix | Endpoints | Dependencies |
|--------|--------|-----------|--------------|
| `analysis` | `/analysis` | `analyze`, `ingest_market_data`, `market_snapshot` | Anthropic SDK, MarketDataService, DuckDB |
| `simulation` | `/simulation` | `simulate`, `list_simulations`, `get_simulation` | AnalystAgentsService, SimulationEngine, DuckDB |
| `outcomes` | `/outcomes` | `resolve_prediction`, `list_predictions`, `accuracy` | DuckDB |

---

## Development

### Prerequisites

- Python 3.12+ (Docker handles this; local dev may use 3.9+ with `from __future__ import annotations`)
- `ANTHROPIC_API_KEY` environment variable set

### Running with Docker (recommended)

```bash
# From repo root
docker compose up -d --build autonoma-agents
docker compose restart mcp-gateway   # so gateway discovers new service

# Verify
curl http://localhost:8003/health
# {"status": "healthy", "service": "autonoma-agents"}
```

### Running Tests

```bash
cd api/autonoma_agents
pip install -e ".[dev]"
python3 -m pytest tests/ -v
```

All 24 tests use mocked Claude API calls — no `ANTHROPIC_API_KEY` needed for tests.

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | (required) | Anthropic API key for Claude calls |
| `AUTONOMA_DB_PATH` | `data/autonoma.duckdb` | Path to DuckDB file |

---

## MCP Gateway Integration

The service is auto-discovered by the MCP Gateway via its OpenAPI spec at `/openapi.json`. No gateway code changes needed.

**MCP tool names** (as they appear in Claude Desktop):

| Tool Name | Endpoint |
|-----------|----------|
| `autonoma_agents_analyze` | `POST /analysis/analyze` |
| `autonoma_agents_ingest_market_data` | `POST /analysis/ingest-market-data` |
| `autonoma_agents_market_snapshot` | `GET /analysis/market-snapshot/{ticker}` |
| `autonoma_agents_simulate` | `POST /simulation/simulate` |
| `autonoma_agents_list_simulations` | `GET /simulation/simulations` |
| `autonoma_agents_get_simulation` | `GET /simulation/simulations/{sim_id}` |
| `autonoma_agents_resolve_prediction` | `POST /outcomes/predictions/{pred_id}/resolve` |
| `autonoma_agents_list_predictions` | `GET /outcomes/predictions` |
| `autonoma_agents_accuracy` | `GET /outcomes/accuracy` |

**Important:** Every endpoint must have an explicit `operation_id` in the router decorator. Auto-generated operation IDs exceed Claude Desktop's 64-character tool name limit when prefixed with the service namespace.

---

## Known Limitations

- **No error handling for Anthropic API failures** — rate limits or timeouts surface as 500 errors
- **No persistent logging** — only uvicorn access logs
- **yfinance reliability** — Yahoo Finance API can be flaky; no retry logic
- **Single-writer DuckDB** — one connection at a time; not suitable for concurrent write workloads
- **No schema migrations** — tables are `CREATE IF NOT EXISTS`; column changes require manual intervention
