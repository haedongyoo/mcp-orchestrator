# Development Roadmap

High-level view of what is built, what is in progress, and what comes next.
Updated as sessions complete. See `dev-log.md` for session-level detail.

---

## Completed

### Platform Foundation (2026-03-22)
- Monorepo scaffold (`api/`, `mcp/`, `db/`, `infra/`)
- Prompt Evaluator service — port 8001
- Prompt Helper service — port 8002
- Shared library (`api/shared/`) — config, DB, common models
- MCP Gateway with FastMCP `OpenAPIProvider` auto-discovery
- Docker Compose local stack
- Caddy reverse proxy (TLS, routing)
- K8s manifests + Azure DevOps CI/CD pipeline targeting AKS
- Integration tests for end-to-end docker compose verification

### MCP Gateway SSE + Claude Desktop (2026-03-23)
- SSE transport for MCP Gateway
- Claude Desktop integration via `mcp-remote` npx bridge
- Caddy self-signed cert trust (macOS Keychain)
- README.md and AGENTS.md authored

### Autonoma Agents — TAASA Prototype (2026-03-30)
- `autonoma-agents` service — port 8003
- 3 analyst agent personas (hawk, bull, contrarian) with Claude `claude-haiku-4-5`
- Multi-agent simulation with debate (disagreement threshold 0.3)
- Prediction outcome tracking + accuracy stats
- DuckDB embedded storage (`data/autonoma.duckdb`)
- 24 tests passing, Docker image healthy, registered with MCP Gateway

---

## In Progress / Near-Term

### Autonoma Agents — Demo Readiness (P0/P1)
- [ ] Add route descriptions so Claude Desktop understands tool chaining (P0)
- [ ] End-to-end verification through Claude Desktop (demo script)
- [ ] Error handling for Anthropic API failures (rate limits, timeouts)
- [ ] Caddy routes + K8s manifests for `autonoma-agents`
- [ ] Verify yfinance works inside Docker container

### Platform Cleanup (carry-over from 2026-03-23)
- [ ] Remove dead code: `discovery.py`, `tool_builder.py` and their tests
- [ ] Sync K8s Caddy ConfigMap with updated Caddyfile (`/messages*` route)
- [ ] Persist evaluation results to PostgreSQL (currently fire-and-forget)
- [ ] Write tests for `server.py` startup function

### Documentation
- [ ] Create CLAUDE.md for project context
- [ ] Update README.md architecture diagram and services table
- [ ] Update AGENTS.md port table (8003 now taken)

---

## Planned — Next Services

### Analyst Memory Service
Give agents persistent memory across sessions. Store past predictions, accuracy history, and reasoning patterns. Surface relevant past analyses during new simulations.

### Alert Engine
Monitor live market data and trigger agent analyses when configurable conditions are met (price threshold, earnings release, Fed announcement). Publish alerts as MCP tool calls.

### Portfolio Context Service
Accept a portfolio snapshot (holdings, weights, cost basis) and enrich all agent analyses with position-aware commentary. "How does this earnings call affect MY holdings?"

---

## Architecture

| Service | Port | Storage | Status |
|---------|------|---------|--------|
| prompt-evaluator | 8001 | PostgreSQL | Live |
| prompt-helper | 8002 | PostgreSQL | Live |
| autonoma-agents | 8003 | DuckDB | Live (local) |
| mcp-gateway | 8100 | — | Live |
| PostgreSQL | 5432 (int) / 5433 (host) | — | Live |
| Caddy | 80, 443 | — | Live |
| *next service* | 8004 | — | — |

**Storage pattern:** DuckDB for self-contained prototype services, PostgreSQL for services needing shared state or migrations.
