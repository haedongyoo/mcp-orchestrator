# Autonoma Agents — TAASA Service Design

**Date**: 2026-03-30
**Status**: Approved
**Target**: Company presentation prototype (3-day build)

## Problem

The engineering team needs a demonstration of autonomous AI agents that can analyze investment data, run multi-agent simulations with debate, track prediction outcomes, and improve over time — all accessible through Claude Desktop via the existing Sona TAASA platform.

## Design

### Architecture

New FastAPI service `autonoma-agents` added to the existing mcp-orchestrator monorepo. The MCP Gateway auto-discovers it via OpenAPI introspection. Claude Desktop is the UI. No new infrastructure — uses existing Caddy, MCP Gateway, and Entra auth.

```
Claude Desktop → Caddy (Entra auth) → MCP Gateway → autonoma-agents:8003
                                                   → prompt-evaluator:8001 (existing)
                                                   → prompt-helper:8002 (existing)
```

### Service: `autonoma-agents`

Single FastAPI service at `api/autonoma_agents/`. Three router groups:

#### Analysis endpoints (auto-become MCP tools)
- `POST /analyze` — ingest text (earnings call, Fed speech, news) and run multi-agent analysis
- `POST /ingest-market-data` — fetch market data for a ticker from Yahoo Finance
- `GET /market-snapshot/{ticker}` — current price, change, volume

#### Simulation endpoints
- `POST /simulate` — run 3 analyst agents, produce consensus with debate
- `GET /simulations` — list past simulations
- `GET /simulations/{id}` — detail with agent predictions + debate

#### Outcome tracking endpoints
- `POST /predictions/{id}/resolve` — record actual market outcome
- `GET /accuracy` — accuracy stats, resolution rate, pending
- `GET /predictions` — list predictions with status

### Multi-Agent Simulation

3 agents for the prototype:

| Agent | Bias | Focus |
|---|---|---|
| `hawk` | Hawkish — rates/inflation | Rate signals, inflation, tightening |
| `bull` | Growth optimist | Earnings momentum, sector tailwinds |
| `contrarian` | Challenges consensus | Crowded positioning, surprises |

**Flow:**
1. Content ingested via `/analyze`
2. Each agent gets content + persona prompt
3. Each calls Claude API (`claude-haiku-4-5` — fast, cheap) to produce `{direction, magnitude, confidence, signals, reasoning}`
4. Weighted aggregation → consensus
5. If disagreement > 0.3 → debate (Round 1: dissenters see majority reasoning; Round 2: majority sees counter-arguments)
6. Results stored, prediction created

**LLM backend:** Anthropic SDK (`anthropic` Python package). Uses existing `ANTHROPIC_API_KEY` from environment.

### Data Storage — Embedded DuckDB

Single DuckDB file at `data/autonoma.duckdb`. No external DB dependency. Tables created on startup.

```python
import duckdb
_conn = duckdb.connect("data/autonoma.duckdb")
```

#### Tables

**`investment_content`**
| Column | Type | Notes |
|---|---|---|
| id | VARCHAR PK | UUID |
| content_text | VARCHAR | Transcript, article |
| content_type | VARCHAR | earnings_call, fed_speech, news, research_note |
| ticker | VARCHAR | Nullable |
| speaker | VARCHAR | Nullable |
| source_url | VARCHAR | Nullable |
| metadata | JSON | Flexible |
| created_at | TIMESTAMP | |

**`simulations`**
| Column | Type | Notes |
|---|---|---|
| id | VARCHAR PK | UUID |
| content_id | VARCHAR FK | |
| consensus_direction | VARCHAR | bullish/bearish/neutral |
| consensus_magnitude | FLOAT | |
| consensus_confidence | FLOAT | |
| agent_predictions | JSON | Array of agent outputs |
| debate_summary | VARCHAR | Nullable |
| debate_rounds_used | INTEGER | |
| dissent | JSON | Dissenting agent names |
| created_at | TIMESTAMP | |

**`predictions`**
| Column | Type | Notes |
|---|---|---|
| id | VARCHAR PK | UUID |
| simulation_id | VARCHAR FK | |
| ticker | VARCHAR | |
| predicted_direction | VARCHAR | up/down/neutral |
| predicted_confidence | FLOAT | |
| horizon_days | INTEGER | 1, 5, 14 |
| actual_pct_change | FLOAT | Nullable — filled on resolve |
| outcome_resolved | BOOLEAN | Default false |
| prediction_correct | BOOLEAN | Nullable |
| created_at | TIMESTAMP | |
| resolved_at | TIMESTAMP | Nullable |

**`agent_config`**
| Column | Type | Notes |
|---|---|---|
| id | VARCHAR PK | UUID |
| config_key | VARCHAR | e.g., simulation_config |
| config_value | JSON | Full config blob |
| updated_at | TIMESTAMP | |

### Docker Compose Integration

Add to existing `docker-compose.yml`:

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

Update `mcp-gateway` SERVICE_URLS to include `http://autonoma-agents:8003`.

Add `autonoma_data:` to volumes.

### Demo Script

1. `docker compose up -d --build`
2. Open Claude Desktop → connect to Sona MCP
3. "Analyze this earnings call transcript: [paste]"
4. "Run a simulation with all agents"
5. "What did the contrarian think?"
6. "Track this as a prediction for AAPL over 5 days"
7. "Resolve the prediction — AAPL went up 3.2%"
8. "Show me our accuracy so far"

## File Structure

```
api/autonoma_agents/
├── Dockerfile
├── pyproject.toml
└── autonoma_agents/
    ├── __init__.py
    ├── app.py                  # FastAPI app, lifespan, health
    ├── db.py                   # DuckDB connection + table init
    ├── routers/
    │   ├── __init__.py
    │   ├── analysis.py         # /analyze, /ingest-market-data, /market-snapshot
    │   ├── simulation.py       # /simulate, /simulations, /simulations/{id}
    │   └── outcomes.py         # /predictions, /predictions/{id}/resolve, /accuracy
    ├── services/
    │   ├── __init__.py
    │   ├── simulation_engine.py  # aggregate, disagreement, debate rounds
    │   ├── analyst_agents.py     # 3 personas + Claude API calls
    │   └── market_data.py        # Yahoo Finance fetcher
    └── schemas.py              # Pydantic request/response models
```

## Modified existing files

- `docker-compose.yml` — add autonoma-agents service + volume
- `mcp-gateway` SERVICE_URLS env var — add http://autonoma-agents:8003
