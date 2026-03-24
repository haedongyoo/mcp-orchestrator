# Development Log

Session-by-session progress tracking for MCP Orchestrator.

---

## 2026-03-22 — Initial Platform Scaffolding

**What was done:**
- Scaffolded entire monorepo structure (`api/`, `mcp/`, `db/`, `infra/`)
- Built Prompt Evaluator service (port 8001): generate test datasets, run evaluations using Claude
- Built Prompt Helper service (port 8002): analyze prompt quality, suggest improvements
- Built shared library (`api/shared/`): config, DB, common models
- Built MCP Gateway with custom OpenAPI auto-discovery (`discovery.py`, `tool_builder.py`)
- Created infrastructure: docker-compose, Caddy reverse proxy, K8s manifests, Azure DevOps pipeline
- Added integration tests for end-to-end docker compose verification

**Key decisions:**
- Monorepo with each service as a separate Python package under `api/`
- Single MCP gateway that auto-discovers all services via OpenAPI introspection
- PostgreSQL + pgvector for data storage (Azure SQL migration planned later)
- Caddy as reverse proxy (handles TLS, routing)
- AKS as deployment target from day one

**Commits:**
- `e1e1563` feat: prompt helper API service
- `98ef9de` feat: MCP gateway with OpenAPI auto-discovery
- `c3fcd47` feat: infrastructure (docker-compose, Caddy, K8s, Azure DevOps)
- `78e87a9` feat: integration tests
- `4695aa1` fix: remove `__init__.py` from test dirs

---

## 2026-03-23 — MCP Gateway SSE Transport & Claude Desktop Integration

**What was done:**
- Connected MCP gateway to Claude Desktop for the first time
- Switched gateway from stdio to SSE transport (`mcp.run(transport="sse")`)
- Configured Caddy with `uri strip_prefix /mcp` for path remapping
- Added `/messages*` Caddy route (required by SSE transport for POST messages)
- Troubleshot and resolved Caddy self-signed certificate trust issues
- Replaced custom OpenAPI-to-MCP tool mapping with FastMCP's built-in `OpenAPIProvider`
- Created comprehensive README.md (local setup, TAASA guide, AKS deployment, infra overview)
- Created AGENTS.md (development workflow rules)

**Key decisions:**
- **OpenAPIProvider over custom code:** FastMCP's `OpenAPIProvider` handles nested schemas correctly. The custom `discovery.py` + `tool_builder.py` broke on complex request bodies (e.g., `PromptInputSpec` with nested objects was mapped to `string` instead of `object`).
- **mcp-remote bridge:** Claude Desktop doesn't natively support SSE MCP transport. The `mcp-remote` npx package bridges stdio (Claude Desktop) to SSE (gateway).
- **HTTPS via Caddy:** Self-signed cert for localhost. Caddy's root CA must be trusted in macOS Keychain.

**Technical learnings:**
- SSE MCP transport uses TWO endpoints: `GET /sse` (event stream) + `POST /messages` (client requests). Both must be routed through Caddy.
- FastMCP import path: `from fastmcp.server.providers.openapi import OpenAPIProvider` (not `fastmcp.providers.openapi`)
- Claude Desktop config (`claude_desktop_config.json`) requires `command` field — the `url` field is not supported in all versions.
- `npx` must use full path (`/opt/homebrew/bin/npx`) in Claude Desktop config since the app doesn't inherit shell PATH.

**Follow-up items:**
- [ ] Verify end-to-end tool invocation through Claude Desktop
- [ ] Remove dead code: `discovery.py`, `tool_builder.py` and their tests
- [ ] Sync K8s Caddy ConfigMap with updated local Caddyfile
- [ ] Add healthcheck + `condition: service_healthy` to docker-compose
- [ ] Write tests for `server.py` startup function
- [ ] Persist evaluation results to PostgreSQL (dataset_id/evaluation_id are fire-and-forget)

**Commits:**
- `8f3d7ab` feat: MCP gateway SSE transport, Claude Desktop integration, and README

---
