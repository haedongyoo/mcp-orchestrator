# New FastAPI Service Scaffold — Skill Design

**Date**: 2026-04-02
**Status**: Approved
**Location**: `/Users/family/Desktop/Code/claude-skills/new-service/`

## Problem

Every new TAASA microservice in the mcp-orchestrator monorepo requires the same ~12 files with near-zero variation in boilerplate. Creating a new service takes 30-45 minutes of mechanical file creation and is error-prone (missing `operation_id`, forgotten `depends_on`, wrong port in Dockerfile vs docker-compose).

## Design

### Skill Type

Claude Code slash command at `/Users/family/Desktop/Code/claude-skills/new-service/new-service.md`. Users install it by symlinking or copying to `.claude/commands/` in their project.

### Inputs

The command collects these inputs via questions:

| Input | Format | Required | Example |
|-------|--------|----------|---------|
| service_name | snake_case | yes | `portfolio_context` |
| description | one-line string | yes | `Portfolio-aware investment analysis` |
| port | integer | yes | `8004` |
| storage | choice | yes | `duckdb` / `postgres` / `azure_sql` / `databricks` / `none` |
| router_names | comma-separated snake_case | yes | `portfolio, holdings` |
| extra_deps | comma-separated pip packages | no | `yfinance>=0.2, pandas>=2.0` |

Derived values:
- `compose_name`: `service_name` with underscores replaced by hyphens (e.g., `portfolio-context`)
- `package_name`: same as `service_name` (e.g., `portfolio_context`)

### Files Generated

All paths relative to repo root.

#### Always generated:

```
api/<service_name>/
├── Dockerfile
├── pyproject.toml
└── <package_name>/
    ├── __init__.py
    ├── app.py
    ├── schemas.py
    ├── service.py
    └── routers/
        ├── __init__.py
        └── <router_name>.py          # one per router
tests/
    ├── __init__.py
    ├── test_app.py
    └── test_<router_name>_router.py   # one per router
```

#### Generated when storage != none:

```
api/<service_name>/<package_name>/
    └── db.py
```

#### Modified:

- `docker-compose.yml` — 4 edits (service block, SERVICE_URLS, depends_on, volume if DB)

### File Contents

#### pyproject.toml

```toml
[project]
name = "<compose-name>"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "anthropic>=0.40",
    # storage-specific:
    #   duckdb: "duckdb>=1.0"
    #   postgres: "mcp-orchestrator-shared"
    #   azure_sql: "pyodbc>=5.0"
    #   databricks: "databricks-sql-connector>=3.0"
    # extra_deps appended here
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "httpx>=0.27", "pytest-asyncio>=0.23"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["<package_name>"]
```

#### Dockerfile

**DuckDB / Databricks / None:**
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY api/<service_name> /app/service
RUN pip install --no-cache-dir /app/service
EXPOSE <port>
CMD ["uvicorn", "<package_name>.app:app", "--host", "0.0.0.0", "--port", "<port>"]
```

**Postgres (uses shared module):**
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY api/shared /app/shared
RUN pip install --no-cache-dir /app/shared
COPY api/<service_name> /app/service
RUN pip install --no-cache-dir --no-deps /app/service && pip install --no-cache-dir fastapi uvicorn[standard] anthropic
EXPOSE <port>
CMD ["uvicorn", "<package_name>.app:app", "--host", "0.0.0.0", "--port", "<port>"]
```

**Azure SQL (needs ODBC driver):**
```dockerfile
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl gnupg2 apt-transport-https \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update && ACCEPT_EULA=Y apt-get install -y msodbcsql18 unixodbc-dev \
    && apt-get clean && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY api/<service_name> /app/service
RUN pip install --no-cache-dir /app/service
EXPOSE <port>
CMD ["uvicorn", "<package_name>.app:app", "--host", "0.0.0.0", "--port", "<port>"]
```

#### app.py

Without DB:
```python
from fastapi import FastAPI
from <package_name>.routers.<router1> import router as <router1>_router
# ... one import per router

app = FastAPI(
    title="<Title> API",
    description="<description>",
    version="0.1.0",
)

app.include_router(<router1>_router)
# ... one include per router

@app.get("/health")
def health():
    return {"status": "healthy", "service": "<compose-name>"}
```

With DB (DuckDB, Azure SQL, Databricks):
```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from <package_name>.db import init_db
from <package_name>.routers.<router1> import router as <router1>_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(
    title="<Title> API",
    description="<description>",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(<router1>_router)

@app.get("/health")
def health():
    return {"status": "healthy", "service": "<compose-name>"}
```

#### service.py

```python
from __future__ import annotations

import re
import json
from anthropic import Anthropic

client = Anthropic()
MODEL = "claude-haiku-4-5"


def _parse_json(text: str) -> dict | list:
    """Strip markdown fences from LLM response and parse JSON."""
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", text.strip())
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    return json.loads(cleaned)


class <ServiceClass>:
    def __init__(self, model: str = MODEL):
        self.model = model

    def _chat(self, system: str, user_content: str, temperature: float = 0.7) -> str:
        response = client.messages.create(
            model=self.model,
            max_tokens=1000,
            temperature=temperature,
            system=system,
            messages=[{"role": "user", "content": user_content}],
        )
        return response.content[0].text
```

`<ServiceClass>` = PascalCase of `service_name` + "Service" (e.g., `PortfolioContextService`).

#### db.py (varies by storage)

**DuckDB:**
```python
from __future__ import annotations
import os
import duckdb

DB_PATH = os.environ.get("<UPPER_SERVICE>_DB_PATH", "data/<service_name>.duckdb")
_conn: duckdb.DuckDBPyConnection | None = None


def get_conn() -> duckdb.DuckDBPyConnection:
    global _conn
    if _conn is None:
        os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
        _conn = duckdb.connect(DB_PATH)
    return _conn


def close_conn() -> None:
    global _conn
    if _conn is not None:
        _conn.close()
        _conn = None


def init_db() -> None:
    get_conn()
    # TODO: Add CREATE TABLE IF NOT EXISTS statements
```

**Azure SQL:**
```python
from __future__ import annotations
import os
import pyodbc

CONNECTION_STRING = os.environ.get(
    "<UPPER_SERVICE>_CONNECTION_STRING",
    "Driver={ODBC Driver 18 for SQL Server};Server=<server>;Database=<db>;Uid=<user>;Pwd=<pass>;Encrypt=yes;TrustServerCertificate=no;",
)
_conn: pyodbc.Connection | None = None


def get_conn() -> pyodbc.Connection:
    global _conn
    if _conn is None or _conn.closed:
        _conn = pyodbc.connect(CONNECTION_STRING)
    return _conn


def close_conn() -> None:
    global _conn
    if _conn is not None:
        _conn.close()
        _conn = None


def init_db() -> None:
    conn = get_conn()
    cursor = conn.cursor()
    # TODO: Add CREATE TABLE IF NOT EXISTS statements
    cursor.close()
```

**Databricks:**
```python
from __future__ import annotations
import os
from databricks import sql as databricks_sql

DATABRICKS_HOST = os.environ.get("<UPPER_SERVICE>_DATABRICKS_HOST", "")
DATABRICKS_HTTP_PATH = os.environ.get("<UPPER_SERVICE>_DATABRICKS_HTTP_PATH", "")
DATABRICKS_TOKEN = os.environ.get("<UPPER_SERVICE>_DATABRICKS_TOKEN", "")
_conn = None


def get_conn():
    global _conn
    if _conn is None:
        _conn = databricks_sql.connect(
            server_hostname=DATABRICKS_HOST,
            http_path=DATABRICKS_HTTP_PATH,
            access_token=DATABRICKS_TOKEN,
        )
    return _conn


def close_conn() -> None:
    global _conn
    if _conn is not None:
        _conn.close()
        _conn = None


def init_db() -> None:
    conn = get_conn()
    cursor = conn.cursor()
    # TODO: Add CREATE TABLE IF NOT EXISTS statements
    cursor.close()
```

**Postgres:** No `db.py` — uses `shared.db` module via import.

#### routers/<name>.py

```python
from __future__ import annotations
from fastapi import APIRouter
from <package_name>.schemas import ...

router = APIRouter(prefix="/<router_name>", tags=["<router_name>"])


@router.get("/", operation_id="list_<router_name>")
def list_<router_name>():
    return []
```

One file per router name provided. Each has `operation_id` on every endpoint.

#### schemas.py

```python
from __future__ import annotations
from pydantic import BaseModel

# Add request/response models here
```

#### tests/test_app.py

```python
import os
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path):
    # DuckDB variant includes: os.environ, importlib.reload, _conn = None
    # Postgres/Azure/Databricks variant: mock db
    # None variant: just TestClient
    from <package_name>.app import app
    return TestClient(app)


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "<compose-name>"
```

#### tests/test_<router>_router.py

```python
import os
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path):
    # Same fixture pattern as test_app.py
    from <package_name>.app import app
    return TestClient(app)


def test_list_<router_name>(client):
    response = client.get("/<router_name>/")
    assert response.status_code == 200
```

### docker-compose.yml Edits

**1. Add service block** (after last service, before mcp-gateway):

```yaml
  <compose-name>:
    build:
      context: .
      dockerfile: api/<service_name>/Dockerfile
    environment:
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
      # storage-specific env vars added here
    ports:
      - "<port>:<port>"
    # volumes only if duckdb:
    #   volumes:
    #     - <service_name>_data:/app/data
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:<port>/health')"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    # depends_on postgres only if storage == postgres
```

**2. Update SERVICE_URLS** in mcp-gateway environment.

**3. Add to mcp-gateway depends_on** with `condition: service_healthy`.

**4. Add volume** (only for DuckDB): `<service_name>_data:` in volumes section.

### Storage-specific environment variables in docker-compose

- **DuckDB:** none (uses default path inside container)
- **Postgres:** `DATABASE_URL: postgresql+psycopg://postgres:postgres@postgres:5432/mcp_orchestrator`
- **Azure SQL:** `<UPPER_SERVICE>_CONNECTION_STRING: ${<UPPER_SERVICE>_CONNECTION_STRING}`
- **Databricks:** `<UPPER_SERVICE>_DATABRICKS_HOST`, `<UPPER_SERVICE>_DATABRICKS_HTTP_PATH`, `<UPPER_SERVICE>_DATABRICKS_TOKEN` (all from env vars)
