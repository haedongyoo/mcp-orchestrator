# MCP Orchestrator

A developer platform where adding a FastAPI endpoint automatically exposes it as a Claude tool via a single MCP gateway. We call this pattern **TAASA** (Tool-as-a-Service-API).

## Architecture

```
Claude Desktop                        Docker / AKS
┌──────────┐     HTTPS/SSE     ┌──────────────────────────────────────┐
│  Claude   │◄────────────────►│  Caddy (reverse proxy, TLS)          │
│  Desktop  │  mcp-remote      │    /mcp/*  → mcp-gateway:8100        │
└──────────┘  npx bridge       │    /messages* → mcp-gateway:8100     │
                               │    /evaluate/* → prompt-evaluator    │
                               │    /helper/*   → prompt-helper       │
                               ├──────────────────────────────────────┤
                               │  MCP Gateway (FastMCP + SSE)         │
                               │    ├── OpenAPIProvider(evaluator)    │
                               │    └── OpenAPIProvider(helper)       │
                               ├───────────────┬──────────────────────┤
                               │  prompt-      │  prompt-             │
                               │  evaluator    │  helper              │
                               │  :8001        │  :8002               │
                               ├───────────────┴──────────────────────┤
                               │  PostgreSQL + pgvector               │
                               └──────────────────────────────────────┘
```

**How it works:** The MCP gateway fetches `/openapi.json` from each registered API service at startup, uses FastMCP's `OpenAPIProvider` to auto-register all endpoints as MCP tools, and serves them over SSE transport. Claude Desktop connects via `mcp-remote` through Caddy's HTTPS endpoint.

## Prerequisites

- Docker & Docker Compose
- Node.js (for `mcp-remote` bridge)
- An Anthropic API key
- Claude Desktop (for tool usage)
- For AKS deployment: Azure CLI, kubectl, an AKS cluster

## Quick Start (Local Development)

### 1. Configure environment

```bash
cp .env.example .env
# Edit .env and set your ANTHROPIC_API_KEY
```

### 2. Start the stack

```bash
docker compose up -d --build
```

This starts: PostgreSQL, prompt-evaluator, prompt-helper, mcp-gateway, and Caddy.

### 3. Verify services

```bash
# Check all containers are running
docker compose ps

# Check service health
curl http://localhost:8001/health   # prompt-evaluator
curl http://localhost:8002/health   # prompt-helper

# Check gateway is serving SSE
curl -k https://localhost/mcp/sse   # Should hang (SSE stream) — Ctrl+C to exit

# Check gateway logs for registered providers
docker compose logs mcp-gateway --tail 20
```

### 4. Connect Claude Desktop

See [Claude Desktop Setup](#claude-desktop-setup) below.

## Claude Desktop Setup

### 1. Trust Caddy's self-signed certificate

```bash
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./caddy-root.crt
sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain ./caddy-root.crt
```

### 2. Configure Claude Desktop

Open the config file:

```bash
open ~/Library/Application\ Support/Claude/claude_desktop_config.json
```

Add the `mcpServers` entry (merge with existing content if the file already has entries):

```json
{
  "mcpServers": {
    "mcp-orchestrator": {
      "command": "/opt/homebrew/bin/npx",
      "args": ["mcp-remote", "https://localhost/mcp/sse"],
      "env": {
        "NODE_TLS_REJECT_UNAUTHORIZED": "0"
      }
    }
  }
}
```

> **Note:** Adjust the `npx` path if yours differs. Run `which npx` to find it.

### 3. Restart Claude Desktop

Quit (Cmd+Q) and reopen Claude Desktop. You should see a hammer icon in the chat input area with the registered tools.

### 4. Test it

Ask Claude something like:

> "Analyze this prompt: You are a helpful assistant that summarizes articles."

Claude will call the `prompt_helper__analyze_prompt` tool through the MCP gateway.

## Adding a New TAASA Service

This is the step-by-step guide to add a new tool-as-a-service API. We'll use `my-tool` as an example (serving on port 8003).

### Step 1: Create the service directory structure

```
api/my_tool/
├── my_tool/
│   ├── __init__.py
│   ├── app.py
│   ├── schemas.py
│   ├── service.py
│   └── routers/
│       ├── __init__.py
│       └── my_tool.py
├── tests/
│   ├── test_my_tool_router.py
│   └── test_my_tool_service.py
├── Dockerfile
└── pyproject.toml
```

### Step 2: Create `pyproject.toml`

```toml
[build-system]
requires = ["setuptools>=68.0"]
build-backend = "setuptools.backends._legacy:_Backend"

[project]
name = "my-tool"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = []

[project.optional-dependencies]
dev = ["pytest", "httpx", "pytest-asyncio"]
```

### Step 3: Create the FastAPI app (`my_tool/app.py`)

```python
from fastapi import FastAPI

app = FastAPI(
    title="My Tool API",
    description="Description of what this tool does",
    version="0.1.0",
)

from my_tool.routers import my_tool as my_tool_router
app.include_router(my_tool_router.router)

@app.get("/health")
def health():
    return {"status": "ok"}
```

### Step 4: Create schemas (`my_tool/schemas.py`)

```python
from pydantic import BaseModel

class MyToolRequest(BaseModel):
    input_text: str
    option: str | None = None

class MyToolResponse(BaseModel):
    result: str
    confidence: float
```

### Step 5: Create the service layer (`my_tool/service.py`)

```python
import anthropic

class MyToolService:
    def __init__(self):
        self.client = anthropic.Anthropic()

    async def process(self, input_text: str, option: str | None = None) -> dict:
        response = self.client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            messages=[{"role": "user", "content": input_text}],
        )
        return {
            "result": response.content[0].text,
            "confidence": 0.95,
        }
```

### Step 6: Create the router (`my_tool/routers/my_tool.py`)

```python
from fastapi import APIRouter
from my_tool.schemas import MyToolRequest, MyToolResponse
from my_tool.service import MyToolService

router = APIRouter(prefix="/my-tool", tags=["my-tool"])
service = MyToolService()

@router.post("/process", response_model=MyToolResponse)
async def process(request: MyToolRequest) -> MyToolResponse:
    result = await service.process(request.input_text, request.option)
    return MyToolResponse(**result)
```

### Step 7: Create the Dockerfile

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY api/shared /app/shared
RUN pip install --no-cache-dir /app/shared

COPY api/my_tool /app/service
RUN pip install --no-cache-dir --no-deps /app/service && pip install --no-cache-dir fastapi uvicorn[standard] anthropic

EXPOSE 8003
CMD ["uvicorn", "my_tool.app:app", "--host", "0.0.0.0", "--port", "8003"]
```

### Step 8: Add to `docker-compose.yml`

Add the service block:

```yaml
  my-tool:
    build:
      context: .
      dockerfile: api/my_tool/Dockerfile
    environment:
      DATABASE_URL: postgresql+psycopg://postgres:postgres@postgres:5432/mcp_orchestrator
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
    ports:
      - "8003:8003"
    depends_on:
      - postgres
```

Update the `mcp-gateway` service's `SERVICE_URLS` to include the new service:

```yaml
  mcp-gateway:
    environment:
      SERVICE_URLS: http://prompt-evaluator:8001,http://prompt-helper:8002,http://my-tool:8003
```

Update `caddy` `depends_on` to include `my-tool`.

### Step 9: Add Caddy routes (`infra/caddy/Caddyfile`)

```
    handle /my-tool/* {
        reverse_proxy my-tool:8003
    }

    handle /services/my-tool/health {
        reverse_proxy my-tool:8003 {
            rewrite /health
        }
    }

    handle /services/my-tool/openapi.json {
        reverse_proxy my-tool:8003 {
            rewrite /openapi.json
        }
    }
```

### Step 10: Create K8s manifest (`infra/k8s/api/my-tool.yaml`)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-tool
  namespace: mcp-orchestrator
spec:
  replicas: 2
  selector:
    matchLabels:
      app: my-tool
  template:
    metadata:
      labels:
        app: my-tool
    spec:
      containers:
        - name: my-tool
          image: mcporchestrator.azurecr.io/my-tool:latest
          ports:
            - containerPort: 8003
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: app-secrets
                  key: database-url
            - name: ANTHROPIC_API_KEY
              valueFrom:
                secretKeyRef:
                  name: app-secrets
                  key: anthropic-api-key
          readinessProbe:
            httpGet:
              path: /health
              port: 8003
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health
              port: 8003
            initialDelaySeconds: 15
            periodSeconds: 20
---
apiVersion: v1
kind: Service
metadata:
  name: my-tool
  namespace: mcp-orchestrator
spec:
  selector:
    app: my-tool
  ports:
    - port: 8003
      targetPort: 8003
  type: ClusterIP
```

### Step 11: Update the Azure DevOps pipeline (`infra/azure-devops/azure-pipelines.yml`)

Add the build and push commands for the new image:

```yaml
docker build -t $(acrName).azurecr.io/my-tool:$(Build.BuildId) -f api/my_tool/Dockerfile .
docker push $(acrName).azurecr.io/my-tool:$(Build.BuildId)
```

Add the container to the deploy step:

```yaml
containers: |
  $(acrName).azurecr.io/my-tool:$(Build.BuildId)
```

### Step 12: Rebuild and verify

```bash
docker compose up -d --build
docker compose logs mcp-gateway --tail 10  # Should show "Added provider for my_tool"
```

Restart Claude Desktop and the new tools will appear automatically.

## What Happens When You Add a Service

```
Developer adds api/my_tool/
         │
         ▼
docker compose up --build
         │
         ├── Builds my-tool Docker image
         ├── Starts my-tool container on port 8003
         │
         ▼
MCP Gateway startup()
         │
         ├── Reads SERVICE_URLS env var
         ├── Fetches http://my-tool:8003/openapi.json
         ├── Creates OpenAPIProvider with the spec
         ├── Registers provider with namespace "my_tool"
         │
         ▼
Tools auto-registered as:
  my_tool__process  (from POST /my-tool/process)
         │
         ▼
Claude Desktop sees new tools
  (after restart via mcp-remote bridge)
```

No gateway code changes needed. The gateway discovers tools from the OpenAPI spec automatically.

## Deploying to AKS

### Prerequisites

- Azure CLI installed and authenticated
- AKS cluster `mcp-aks` in resource group `mcp-rg`
- ACR `mcporchestrator` created and attached to AKS

### Step 1: Authenticate

```bash
az login
az aks get-credentials --resource-group mcp-rg --name mcp-aks
az acr login --name mcporchestrator
```

### Step 2: Build and push images

```bash
docker build -t mcporchestrator.azurecr.io/prompt-evaluator:latest -f api/prompt_evaluator/Dockerfile .
docker build -t mcporchestrator.azurecr.io/prompt-helper:latest -f api/prompt_helper/Dockerfile .
docker build -t mcporchestrator.azurecr.io/mcp-gateway:latest -f mcp/gateway/Dockerfile .

docker push mcporchestrator.azurecr.io/prompt-evaluator:latest
docker push mcporchestrator.azurecr.io/prompt-helper:latest
docker push mcporchestrator.azurecr.io/mcp-gateway:latest
```

### Step 3: Create namespace and secrets

```bash
kubectl apply -f infra/k8s/namespace.yaml

kubectl create secret generic postgres-secret \
  --from-literal=username=postgres \
  --from-literal=password=YOUR_SECURE_PASSWORD \
  -n mcp-orchestrator

kubectl create secret generic app-secrets \
  --from-literal=database-url='postgresql+psycopg://postgres:YOUR_SECURE_PASSWORD@postgres:5432/mcp_orchestrator' \
  --from-literal=anthropic-api-key='sk-ant-YOUR_KEY' \
  -n mcp-orchestrator
```

### Step 4: Deploy manifests (in order)

```bash
kubectl apply -f infra/k8s/postgres/
kubectl apply -f infra/k8s/api/
kubectl apply -f infra/k8s/mcp/
kubectl apply -f infra/k8s/caddy/
```

### Step 5: Verify deployment

```bash
kubectl get pods -n mcp-orchestrator
kubectl get svc -n mcp-orchestrator

# Get the Caddy LoadBalancer external IP
kubectl get svc caddy -n mcp-orchestrator -o jsonpath='{.status.loadBalancer.ingress[0].ip}'
```

### Step 6: Connect Claude Desktop to AKS

Update your `claude_desktop_config.json` to point at the AKS endpoint:

```json
{
  "mcpServers": {
    "mcp-orchestrator": {
      "command": "/opt/homebrew/bin/npx",
      "args": ["mcp-remote", "https://<CADDY_EXTERNAL_IP>/mcp/sse"]
    }
  }
}
```

### CI/CD via Azure DevOps

The pipeline at `infra/azure-devops/azure-pipelines.yml` automates Build, Test, and Deploy on push to `main`. It uses:

| Variable | Value |
|----------|-------|
| acrName | `mcporchestrator` |
| aksCluster | `mcp-aks` |
| aksResourceGroup | `mcp-rg` |
| namespace | `mcp-orchestrator` |

## Infrastructure Guide

### Services & Ports

| Service | Container Port | Docker Compose Port | Protocol |
|---------|---------------|-------------------|----------|
| PostgreSQL | 5432 | 5433 | TCP |
| prompt-evaluator | 8001 | 8001 | HTTP |
| prompt-helper | 8002 | 8002 | HTTP |
| mcp-gateway | 8100 | 8101 | SSE |
| Caddy | 80, 443 | 80, 443 | HTTP/HTTPS |

### Caddy (Reverse Proxy)

Caddy handles TLS termination and request routing. Key configuration:

- **Local dev:** Auto-generates self-signed certs for `localhost`
- **Production:** Set `CADDY_DOMAIN` to your domain for automatic ACME/Let's Encrypt certs
- **MCP routing:** `/mcp/*` is proxied to the gateway with path prefix stripping; `/messages*` is a separate route required by SSE transport

Config location: `infra/caddy/Caddyfile`

### Kubernetes

All K8s manifests live under `infra/k8s/`:

```
infra/k8s/
├── namespace.yaml           # mcp-orchestrator namespace
├── secrets/
│   └── secrets-template.yaml  # DO NOT commit with real values
├── postgres/
│   ├── deployment.yaml      # pgvector:pg16, 1 replica
│   ├── service.yaml         # ClusterIP :5432
│   └── pvc.yaml             # 10Gi managed-premium
├── api/
│   ├── prompt-evaluator.yaml  # 2 replicas, health probes
│   └── prompt-helper.yaml     # 2 replicas, health probes
├── mcp/
│   └── gateway.yaml         # 1 replica
└── caddy/
    ├── deployment.yaml      # 1 replica, ConfigMap mount
    ├── service.yaml         # LoadBalancer :80, :443
    └── configmap.yaml       # Caddyfile for K8s
```

When adding a new service, create a new YAML in `infra/k8s/api/` following the existing pattern and update `infra/k8s/caddy/configmap.yaml` with the new routes.

### Docker Compose

Local development uses `docker-compose.yml`. Key points:

- All services share the same Docker network
- PostgreSQL data persists in the `pgdata` volume
- Caddy cert data persists in `caddy_data` and `caddy_config` volumes
- The gateway reads `SERVICE_URLS` to discover backend services

### Shared Library

`api/shared/` is a Python package installed into every service container. It provides:

- **`Settings`** — Pydantic settings class with env var parsing
- **`get_engine()` / `get_session_factory()`** — SQLAlchemy database setup
- **`Base`** — Declarative ORM base class
- **`AuditLog`** — Common audit logging model

## Running Tests

```bash
# Unit tests (no Docker required)
pip install -e api/shared[dev]
pip install -e api/prompt_evaluator[dev]
pip install -e api/prompt_helper[dev]
pip install -e mcp/gateway[dev]
pytest api/ mcp/ -v

# Integration tests (requires docker compose up)
RUN_INTEGRATION=1 pytest tests/ -v
```

## Project Structure

```
mcp-orchestrator/
├── api/                    # TAASA services (each folder = one tool service)
│   ├── prompt_evaluator/   # Generates test datasets, evaluates prompts
│   ├── prompt_helper/      # Analyzes prompts, suggests improvements
│   └── shared/             # Shared library (config, DB, models)
├── mcp/
│   └── gateway/            # MCP gateway (auto-discovers services)
├── db/
│   ├── init.sql            # Database bootstrap
│   └── alembic/            # Schema migrations
├── infra/
│   ├── caddy/              # Reverse proxy config
│   ├── k8s/                # Kubernetes manifests
│   └── azure-devops/       # CI/CD pipeline
├── tests/                  # Integration tests
├── docker-compose.yml      # Local dev stack
└── .env.example            # Environment template
```
