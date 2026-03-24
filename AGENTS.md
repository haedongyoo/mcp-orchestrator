# AGENTS.md

This file provides guidance to AI agents (Claude Code, Gemini CLI, etc.) when working with code in this repository.

## Development Workflow

### Feature Development Cycle

Every development item follows this cycle. No exceptions.

```
main (git pull) → git checkout -b feat/<item-name> → develop → push → PR → merge → switch back to main
```

Step-by-step:
1. `git checkout main && git pull origin main`
2. `git checkout -b feat/<item-name>`
3. Develop — commit as needed within the branch
4. Update `dev-log.md` with what was done, key decisions, and any follow-up items
5. `git push -u origin feat/<item-name>`
6. Create PR via `gh pr create`
7. Merge PR via `gh pr merge --squash --delete-branch`
8. `git checkout main && git pull origin main`
9. Repeat for next feature

### Bug Fix Cycle

Bug fixes use `bugfix/` branches:

```
main (git pull) → git checkout -b bugfix/<description> → fix → push → PR → merge → switch back to main
```

### Development Planning Rules

1. **Check `dev-log.md` before starting work** — understand recent context and what was last done.
2. **After completing a feature** — update `dev-log.md` with session notes (what was done, decisions, follow-ups).
3. **Development plans live in `docs/plans/`** — for any significant work, create or reference a plan document.

## Commands

### Local Development (Docker Compose)

```bash
# Start the full stack
docker compose up -d --build

# View logs
docker compose logs -f mcp-gateway
docker compose logs -f prompt-evaluator
docker compose logs -f prompt-helper

# Rebuild a single service after code changes
docker compose up -d --build mcp-gateway

# Restart Caddy after Caddyfile changes
docker compose restart caddy

# Run unit tests
pip install -e api/shared[dev]
pip install -e api/prompt_evaluator[dev]
pip install -e api/prompt_helper[dev]
pip install -e mcp/gateway[dev]
pytest api/ mcp/ -v

# Run integration tests (requires docker compose up)
RUN_INTEGRATION=1 pytest tests/ -v

# Check MCP gateway status
docker compose logs mcp-gateway --tail 20
```

### Database Migrations (Alembic)

```bash
cd db
python3 -m alembic revision --autogenerate -m "describe the change"
python3 -m alembic upgrade head
python3 -m alembic current
python3 -m alembic downgrade -1
```

### AKS Deployment

```bash
# Authenticate
az login
az aks get-credentials --resource-group mcp-rg --name mcp-aks
az acr login --name mcporchestrator

# Build and push
docker build -t mcporchestrator.azurecr.io/<service>:latest -f <dockerfile> .
docker push mcporchestrator.azurecr.io/<service>:latest

# Deploy
kubectl apply -f infra/k8s/namespace.yaml
kubectl apply -f infra/k8s/postgres/
kubectl apply -f infra/k8s/api/
kubectl apply -f infra/k8s/mcp/
kubectl apply -f infra/k8s/caddy/
```

## Architecture

```
mcp-orchestrator/
├── api/                    # TAASA services (each folder = one tool service)
│   ├── prompt_evaluator/   # Generates test datasets, evaluates prompts
│   │   ├── prompt_evaluator/
│   │   │   ├── app.py          # FastAPI app
│   │   │   ├── schemas.py      # Pydantic request/response schemas
│   │   │   ├── service.py      # Business logic (Claude integration)
│   │   │   └── routers/        # API route handlers
│   │   ├── tests/
│   │   ├── Dockerfile
│   │   └── pyproject.toml
│   ├── prompt_helper/      # Analyzes prompts, suggests improvements
│   │   └── (same structure as prompt_evaluator)
│   └── shared/             # Shared library (config, DB, models)
│       └── shared/
│           ├── config.py       # Settings (pydantic-settings)
│           ├── db.py           # SQLAlchemy engine, session factories
│           └── models.py       # Common ORM models (AuditLog)
├── mcp/
│   └── gateway/            # MCP gateway (auto-discovers API services)
│       └── gateway/
│           └── server.py       # FastMCP + OpenAPIProvider, SSE transport
├── db/
│   ├── init.sql            # Database bootstrap (pgvector, uuid-ossp)
│   └── alembic/            # Schema migrations
├── infra/
│   ├── caddy/Caddyfile     # Reverse proxy + TLS configuration
│   ├── k8s/                # Kubernetes manifests (AKS deployment)
│   │   ├── namespace.yaml
│   │   ├── secrets/        # DO NOT commit with real values
│   │   ├── postgres/       # Deployment, Service, PVC
│   │   ├── api/            # One YAML per API service
│   │   ├── mcp/            # Gateway deployment
│   │   └── caddy/          # Deployment, Service, ConfigMap
│   └── azure-devops/       # CI/CD pipeline
├── tests/                  # Integration tests
├── docker-compose.yml      # Local dev stack
├── .env.example            # Environment template
└── dev-log.md              # Development progress log
```

## Key Concepts

### TAASA (Tool-as-a-Service-API)

The core pattern: each FastAPI service under `api/` automatically becomes a Claude tool.

```
Developer adds api/my_tool/ with FastAPI endpoints
    → MCP gateway reads /openapi.json at startup
    → OpenAPIProvider registers endpoints as MCP tools
    → Claude Desktop sees new tools (no gateway code changes needed)
```

### Adding a New Service

When adding a new TAASA service, you must touch these files:

1. `api/<name>/` — Service code, Dockerfile, pyproject.toml
2. `docker-compose.yml` — Service block + add URL to gateway's SERVICE_URLS
3. `infra/caddy/Caddyfile` — Route, health, and openapi.json handlers
4. `infra/k8s/api/<name>.yaml` — K8s Deployment + Service
5. `infra/k8s/caddy/configmap.yaml` — K8s Caddyfile (keep in sync)
6. `infra/azure-devops/azure-pipelines.yml` — Build + push + deploy

See README.md for the full step-by-step guide with code examples.

### MCP Gateway

- Runs FastMCP with SSE transport on port 8100
- Uses `OpenAPIProvider` for auto-discovery (not custom schema mapping)
- Each service gets a namespace prefix: `{service_name}__{tool_name}`
- Discovers tools from `SERVICE_URLS` env var at startup
- Claude Desktop connects via `mcp-remote` npx bridge through Caddy HTTPS

### Caddy Routing (Important)

SSE MCP transport requires two Caddy routes:
- `/mcp/*` with `uri strip_prefix /mcp` → gateway (for SSE stream)
- `/messages*` without prefix strip → gateway (for client-to-server POST)

Missing either route causes silent tool call failures.

### Port Assignments

| Service | Port | Next available: 8003 |
|---------|------|---------------------|
| prompt-evaluator | 8001 | |
| prompt-helper | 8002 | |
| mcp-gateway | 8100 | |
| PostgreSQL | 5432 (internal), 5433 (host) | |
| Caddy | 80, 443 | |

### Service Structure Convention

Every API service follows this structure:

```
api/<service_name>/
├── <service_name>/
│   ├── __init__.py
│   ├── app.py           # FastAPI app, router wiring, /health endpoint
│   ├── schemas.py       # Pydantic request/response models
│   ├── service.py       # Business logic class
│   ├── db_models.py     # SQLAlchemy models (if needed)
│   └── routers/
│       ├── __init__.py
│       └── <name>.py    # Route handlers (prefix: /<name>)
├── tests/
│   ├── test_<name>_router.py
│   └── test_<name>_service.py
├── Dockerfile
└── pyproject.toml
```

### Shared Library

`api/shared/` is installed into every service container. It provides:
- `Settings` — Pydantic settings with env var parsing
- `get_engine()` / `get_session_factory()` — SQLAlchemy setup
- `Base` — Declarative ORM base
- `AuditLog` — Common audit model

## Environment Variables

Minimum required in `.env`:

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/mcp_orchestrator
ANTHROPIC_API_KEY=sk-ant-...
```

Full list in `.env.example`.

## CI/CD Pipeline

**Flow:** Push to `main` → Azure DevOps builds images → pushes to ACR → deploys K8s manifests to AKS.

**Config:** `infra/azure-devops/azure-pipelines.yml`

| Variable | Value |
|----------|-------|
| acrName | `mcporchestrator` |
| aksCluster | `mcp-aks` |
| aksResourceGroup | `mcp-rg` |
| namespace | `mcp-orchestrator` |

**Stages:** Build (Docker images) → Test (pytest) → Deploy (K8s manifests, main branch only)
