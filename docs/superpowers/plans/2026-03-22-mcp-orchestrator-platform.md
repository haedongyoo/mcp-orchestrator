# MCP Orchestrator Platform — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a developer platform where adding a FastAPI endpoint auto-exposes it as a Claude tool via a single MCP gateway that discovers services through OpenAPI introspection.

**Architecture:** Monorepo with `api/` (FastAPI services) and `mcp/` (single FastMCP gateway). The gateway reads each API service's `/openapi.json` at startup and dynamically registers MCP tools. All services containerized, orchestrated by Caddy reverse proxy, deployed to AKS via Azure DevOps with ACR. PostgreSQL (pgvector-ready) for metadata persistence.

**Tech Stack:** Python 3.12, FastAPI, FastMCP, SQLAlchemy + Alembic, PostgreSQL (pgvector), Docker, Kubernetes (AKS), Caddy, Azure DevOps CI/CD, ACR

---

## File Structure

```
mcp-orchestrator/
├── pyproject.toml                          # Monorepo root — workspace config, shared dev deps
├── .env.example                            # Template for all env vars
├── .gitignore
├── docker-compose.yml                      # Local dev: postgres, caddy, api services, mcp gateway
│
├── api/
│   ├── shared/                             # Shared library used by all API services
│   │   ├── pyproject.toml
│   │   ├── shared/
│   │   │   ├── __init__.py
│   │   │   ├── config.py                   # Pydantic Settings — loads .env, DB URL, API keys
│   │   │   ├── db.py                       # SQLAlchemy engine, sessionmaker, Base
│   │   │   └── models.py                   # Shared DB models (service_registry, audit_log)
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── test_config.py
│   │       └── test_db.py
│   │
│   ├── prompt_evaluator/                   # Prompt Evaluator FastAPI service
│   │   ├── pyproject.toml
│   │   ├── Dockerfile
│   │   ├── prompt_evaluator/
│   │   │   ├── __init__.py
│   │   │   ├── app.py                      # FastAPI app, lifespan, mount routers
│   │   │   ├── routers/
│   │   │   │   ├── __init__.py
│   │   │   │   └── evaluator.py            # POST /evaluate, POST /generate-dataset, GET /results/{id}
│   │   │   ├── schemas.py                  # Pydantic request/response models
│   │   │   ├── service.py                  # Core evaluator logic (ported from SkillJar)
│   │   │   └── db_models.py               # Evaluation-specific DB models
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── test_evaluator_router.py
│   │       └── test_evaluator_service.py
│   │
│   └── prompt_helper/                      # Prompt Helper FastAPI service
│       ├── pyproject.toml
│       ├── Dockerfile
│       ├── prompt_helper/
│       │   ├── __init__.py
│       │   ├── app.py                      # FastAPI app
│       │   ├── routers/
│       │   │   ├── __init__.py
│       │   │   └── helper.py               # POST /analyze, POST /suggest
│       │   ├── schemas.py                  # Pydantic request/response models
│       │   └── service.py                  # Core helper logic
│       └── tests/
│           ├── __init__.py
│           ├── test_helper_router.py
│           └── test_helper_service.py
│
├── mcp/
│   └── gateway/                            # Single MCP Gateway — auto-discovers all APIs
│       ├── pyproject.toml
│       ├── Dockerfile
│       ├── gateway/
│       │   ├── __init__.py
│       │   ├── server.py                   # FastMCP server entrypoint
│       │   ├── discovery.py                # OpenAPI introspection + dynamic tool registration
│       │   └── tool_builder.py             # Converts OpenAPI operations → MCP tools
│       └── tests/
│           ├── __init__.py
│           ├── test_discovery.py
│           └── test_tool_builder.py
│
├── infra/
│   ├── caddy/
│   │   └── Caddyfile                       # Reverse proxy routes for all services
│   ├── k8s/
│   │   ├── namespace.yaml
│   │   ├── postgres/
│   │   │   ├── deployment.yaml
│   │   │   ├── service.yaml
│   │   │   └── pvc.yaml
│   │   ├── caddy/
│   │   │   ├── deployment.yaml
│   │   │   ├── service.yaml
│   │   │   └── configmap.yaml
│   │   ├── secrets/
│   │   │   └── secrets-template.yaml       # Template — do NOT commit real values
│   │   ├── api/
│   │   │   ├── prompt-evaluator.yaml       # Deployment + Service
│   │   │   └── prompt-helper.yaml          # Deployment + Service
│   │   └── mcp/
│   │       └── gateway.yaml                # Deployment + Service
│   └── azure-devops/
│       └── azure-pipelines.yml             # CI/CD pipeline: build → ACR → AKS deploy
│
├── tests/                                  # Integration tests (docker compose)
│   ├── __init__.py
│   └── test_integration.py
│
└── db/
    ├── alembic.ini
    ├── alembic/
    │   ├── env.py
    │   ├── script.py.mako
    │   └── versions/                       # Migration files
    └── init.sql                            # Bootstrap: create DB, enable pgvector extension
```

---

## Task 1: Project Scaffolding & Shared Library

**Files:**
- Create: `pyproject.toml` (root)
- Create: `.gitignore`
- Create: `.env.example`
- Create: `api/shared/pyproject.toml`
- Create: `api/shared/shared/__init__.py`
- Create: `api/shared/shared/config.py`
- Create: `api/shared/shared/db.py`
- Create: `api/shared/shared/models.py`
- Create: `api/shared/tests/__init__.py`
- Create: `api/shared/tests/test_config.py`
- Create: `api/shared/tests/test_db.py`

### Steps

- [ ] **Step 1: Initialize git repo**

```bash
cd /Users/family/Desktop/Code/mcp-orchestrator
git init
```

- [ ] **Step 2: Create root pyproject.toml**

```toml
[project]
name = "mcp-orchestrator"
version = "0.1.0"
description = "Tool-as-a-Service platform — FastAPI services auto-exposed as Claude tools via MCP gateway"
requires-python = ">=3.12"

[tool.pytest.ini_options]
testpaths = ["api", "mcp"]
asyncio_mode = "auto"

[tool.ruff]
target-version = "py312"
line-length = 120
```

- [ ] **Step 3: Create .gitignore**

```gitignore
__pycache__/
*.pyc
*.egg-info/
dist/
.eggs/
*.env
.venv/
venv/
.pytest_cache/
.ruff_cache/
.mypy_cache/
```

- [ ] **Step 4: Create .env.example**

```env
# Database
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/mcp_orchestrator

# Anthropic
ANTHROPIC_API_KEY=sk-ant-...

# Voyage AI (for future RAG)
VOYAGEAI_API_KEY=pa-...

# Service Discovery — comma-separated base URLs the MCP gateway will introspect
SERVICE_URLS=http://prompt-evaluator:8001,http://prompt-helper:8002

# Caddy
CADDY_DOMAIN=localhost
```

- [ ] **Step 5: Create shared library pyproject.toml**

```toml
[project]
name = "mcp-orchestrator-shared"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "sqlalchemy>=2.0",
    "psycopg[binary]>=3.1",
    "pydantic-settings>=2.0",
    "alembic>=1.13",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "pytest-asyncio>=0.23"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

- [ ] **Step 6: Write failing test for config**

```python
# api/shared/tests/test_config.py
import os
import pytest


def test_settings_loads_from_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5432/testdb")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    monkeypatch.setenv("SERVICE_URLS", "http://svc1:8000,http://svc2:8001")

    # Force reimport to pick up env
    from shared.config import Settings
    s = Settings()
    assert s.database_url == "postgresql+psycopg://u:p@localhost:5432/testdb"
    assert s.anthropic_api_key == "sk-ant-test"
    assert s.service_urls == ["http://svc1:8000", "http://svc2:8001"]


def test_settings_service_urls_parses_csv(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5432/testdb")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    monkeypatch.setenv("SERVICE_URLS", "http://a:8000")

    from shared.config import Settings
    s = Settings()
    assert s.service_urls == ["http://a:8000"]
```

- [ ] **Step 7: Run test to verify it fails**

```bash
cd /Users/family/Desktop/Code/mcp-orchestrator/api/shared
pip install -e ".[dev]" && pytest tests/test_config.py -v
```
Expected: FAIL — `shared.config` module doesn't exist yet.

- [ ] **Step 8: Implement config.py**

```python
# api/shared/shared/__init__.py
# Shared library for mcp-orchestrator API services

# api/shared/shared/config.py
from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    anthropic_api_key: str
    voyageai_api_key: str = ""
    service_urls: list[str] = []
    caddy_domain: str = "localhost"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @field_validator("service_urls", mode="before")
    @classmethod
    def parse_service_urls(cls, v):
        if isinstance(v, str):
            return [u.strip() for u in v.split(",") if u.strip()]
        return v
```

- [ ] **Step 9: Run test to verify it passes**

```bash
cd /Users/family/Desktop/Code/mcp-orchestrator/api/shared
pytest tests/test_config.py -v
```
Expected: PASS

- [ ] **Step 10: Write failing test for db module**

```python
# api/shared/tests/test_db.py
from sqlalchemy import text


def test_engine_creates_from_url(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///test.db")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")

    from shared.db import get_engine
    engine = get_engine("sqlite:///test.db")
    assert engine is not None
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1"))
        assert result.scalar() == 1


def test_base_model_exists():
    from shared.db import Base
    assert hasattr(Base, "metadata")
```

- [ ] **Step 11: Run test to verify it fails**

```bash
pytest tests/test_db.py -v
```
Expected: FAIL — `shared.db` doesn't exist.

- [ ] **Step 12: Implement db.py**

```python
# api/shared/shared/db.py
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


def get_engine(database_url: str):
    return create_engine(database_url, echo=False)


def get_session_factory(database_url: str):
    engine = get_engine(database_url)
    return sessionmaker(bind=engine)
```

- [ ] **Step 13: Run test to verify it passes**

```bash
pytest tests/test_db.py -v
```
Expected: PASS

- [ ] **Step 14: Write failing test for AuditLog model**

```python
# Append to api/shared/tests/test_db.py

def test_audit_log_table_creates():
    from shared.db import Base, get_engine
    from shared.models import AuditLog  # noqa: F401

    engine = get_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    from sqlalchemy.orm import Session
    with Session(engine) as session:
        log = AuditLog(service_name="test-svc", action="test-action", payload='{"key": "val"}')
        session.add(log)
        session.commit()

        result = session.query(AuditLog).first()
        assert result.service_name == "test-svc"
        assert result.action == "test-action"
        assert result.id is not None
        assert result.created_at is not None
```

- [ ] **Step 15: Run test to verify it fails**

```bash
pytest tests/test_db.py::test_audit_log_table_creates -v
```
Expected: FAIL — `shared.models` doesn't exist yet.

- [ ] **Step 16: Implement shared models**

```python
# api/shared/shared/models.py
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column
from shared.db import Base


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    service_name: Mapped[str] = mapped_column(String(255))
    action: Mapped[str] = mapped_column(String(255))
    payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
```

- [ ] **Step 17: Run test to verify it passes**

```bash
pytest tests/test_db.py -v
```
Expected: PASS — all 3 tests pass.

- [ ] **Step 18: Commit**

```bash
git add pyproject.toml .gitignore .env.example api/shared/
git commit -m "feat: project scaffolding with shared config, db, and models"
```

---

## Task 2: Database Setup (PostgreSQL + Alembic Migrations)

**Files:**
- Create: `db/init.sql`
- Create: `db/alembic.ini`
- Create: `db/alembic/env.py`
- Create: `db/alembic/script.py.mako`
- Create: `db/alembic/versions/.gitkeep`

### Steps

- [ ] **Step 1: Create init.sql**

```sql
-- db/init.sql
-- Bootstrap script for PostgreSQL
CREATE DATABASE mcp_orchestrator;
\c mcp_orchestrator;
CREATE EXTENSION IF NOT EXISTS vector;  -- pgvector for future RAG
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
```

- [ ] **Step 2: Create alembic.ini**

```ini
# db/alembic.ini
[alembic]
script_location = alembic
sqlalchemy.url = postgresql+psycopg://postgres:postgres@localhost:5432/mcp_orchestrator

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
datefmt = %H:%M:%S
```

- [ ] **Step 3: Create alembic env.py**

```python
# db/alembic/env.py
import sys
from pathlib import Path
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context

# Add shared lib to path so models are importable
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".." / "api" / "shared"))

from shared.db import Base
from shared.models import AuditLog  # noqa: F401 — registers models with Base.metadata

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline():
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

- [ ] **Step 4: Create script.py.mako template**

```mako
# db/alembic/script.py.mako
"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision: str = ${repr(up_revision)}
down_revision: Union[str, None] = ${repr(down_revision)}
branch_labels: Union[str, Sequence[str], None] = ${repr(branch_labels)}
depends_on: Union[str, Sequence[str], None] = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
```

- [ ] **Step 5: Create versions directory**

```bash
mkdir -p db/alembic/versions && touch db/alembic/versions/.gitkeep
```

- [ ] **Step 6: Commit**

```bash
git add db/
git commit -m "feat: database setup with Alembic migrations and pgvector init"
```

---

## Task 3: Prompt Evaluator API Service

**Files:**
- Create: `api/prompt_evaluator/pyproject.toml`
- Create: `api/prompt_evaluator/Dockerfile`
- Create: `api/prompt_evaluator/prompt_evaluator/__init__.py`
- Create: `api/prompt_evaluator/prompt_evaluator/app.py`
- Create: `api/prompt_evaluator/prompt_evaluator/schemas.py`
- Create: `api/prompt_evaluator/prompt_evaluator/service.py`
- Create: `api/prompt_evaluator/prompt_evaluator/db_models.py`
- Create: `api/prompt_evaluator/prompt_evaluator/routers/__init__.py`
- Create: `api/prompt_evaluator/prompt_evaluator/routers/evaluator.py`
- Create: `api/prompt_evaluator/tests/__init__.py`
- Create: `api/prompt_evaluator/tests/test_evaluator_service.py`
- Create: `api/prompt_evaluator/tests/test_evaluator_router.py`

### Steps

- [ ] **Step 1: Create pyproject.toml**

```toml
[project]
name = "prompt-evaluator"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "anthropic>=0.40",
    "mcp-orchestrator-shared",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "httpx>=0.27", "pytest-asyncio>=0.23"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["prompt_evaluator"]
```

- [ ] **Step 2: Create Pydantic schemas**

```python
# api/prompt_evaluator/prompt_evaluator/schemas.py
from pydantic import BaseModel


class PromptInputSpec(BaseModel):
    """Describes expected prompt input variables and their descriptions."""
    variables: dict[str, str]  # e.g. {"height": "athlete height in cm", "goal": "training goal"}


class GenerateDatasetRequest(BaseModel):
    task_description: str
    prompt_inputs_spec: PromptInputSpec
    num_cases: int = 3


class TestCase(BaseModel):
    prompt_inputs: dict[str, str]
    solution_criteria: list[str]
    task_description: str
    scenario: str


class GenerateDatasetResponse(BaseModel):
    dataset_id: str
    test_cases: list[TestCase]


class EvaluateRequest(BaseModel):
    prompt_template: str
    dataset_id: str | None = None
    test_cases: list[TestCase] | None = None
    extra_criteria: str | None = None


class EvaluationResult(BaseModel):
    output: str
    test_case: TestCase
    score: float
    reasoning: str


class EvaluateResponse(BaseModel):
    evaluation_id: str
    results: list[EvaluationResult]
    average_score: float
```

- [ ] **Step 3: Write failing test for evaluator service**

```python
# api/prompt_evaluator/tests/__init__.py

# api/prompt_evaluator/tests/test_evaluator_service.py
import pytest
from unittest.mock import MagicMock, patch


def test_generate_unique_ideas_returns_list():
    from prompt_evaluator.service import PromptEvaluatorService

    mock_response = MagicMock()
    mock_response.content = [MagicMock(text='["idea 1", "idea 2", "idea 3"]')]

    with patch("prompt_evaluator.service.client") as mock_client:
        mock_client.messages.create.return_value = mock_response
        svc = PromptEvaluatorService()
        ideas = svc.generate_unique_ideas(
            task_description="Write a meal plan",
            prompt_inputs_spec={"height": "cm", "weight": "kg"},
            num_cases=3,
        )
    assert isinstance(ideas, list)
    assert len(ideas) == 3


def test_grade_output_returns_score():
    from prompt_evaluator.service import PromptEvaluatorService

    mock_response = MagicMock()
    mock_response.content = [MagicMock(
        text='{"strengths": ["good"], "weaknesses": ["none"], "reasoning": "solid", "score": 8}'
    )]

    test_case = {
        "task_description": "Write a plan",
        "prompt_inputs": {"height": "180"},
        "solution_criteria": ["includes calories"],
    }

    with patch("prompt_evaluator.service.client") as mock_client:
        mock_client.messages.create.return_value = mock_response
        svc = PromptEvaluatorService()
        result = svc.grade_output(test_case, "some output", extra_criteria=None)
    assert result["score"] == 8
    assert "reasoning" in result
```

- [ ] **Step 4: Run test to verify it fails**

```bash
cd /Users/family/Desktop/Code/mcp-orchestrator/api/prompt_evaluator
pip install -e ".[dev]" -e "../shared" && pytest tests/test_evaluator_service.py -v
```
Expected: FAIL — module doesn't exist.

- [ ] **Step 5: Implement service.py (port from SkillJar PromptEvaluator)**

```python
# api/prompt_evaluator/prompt_evaluator/__init__.py

# api/prompt_evaluator/prompt_evaluator/service.py
import re
import json
from textwrap import dedent
from statistics import mean
from concurrent.futures import ThreadPoolExecutor, as_completed
from anthropic import Anthropic

client = Anthropic()
MODEL = "claude-haiku-4-5"


class PromptEvaluatorService:
    def __init__(self, max_concurrent: int = 3, model: str = MODEL):
        self.max_concurrent = max_concurrent
        self.model = model

    def _chat(self, messages: list, system: str | None = None,
              temperature: float = 1.0, stop_sequences: list[str] | None = None) -> str:
        params = {"model": self.model, "max_tokens": 1000, "messages": messages, "temperature": temperature}
        if system:
            params["system"] = system
        if stop_sequences:
            params["stop_sequences"] = stop_sequences
        response = client.messages.create(**params)
        return response.content[0].text

    def _render(self, template: str, variables: dict) -> str:
        result = template
        for key, value in variables.items():
            result = result.replace("{" + key + "}", str(value))
        return result.replace("{{", "{").replace("}}", "}")

    def generate_unique_ideas(self, task_description: str,
                              prompt_inputs_spec: dict[str, str], num_cases: int) -> list[str]:
        prompt_inputs_str = ", ".join(f'"{k}": str # {v}' for k, v in prompt_inputs_spec.items())
        prompt = dedent("""\
            Generate {num_cases} unique, diverse ideas for testing a prompt that accomplishes this task:

            <task_description>{task_description}</task_description>
            <prompt_inputs>{prompt_inputs}</prompt_inputs>

            Output as a JSON array of brief descriptions.
            ```json
            ["idea1", "idea2", ...]
            ```
            Ensure each idea is clearly distinct, relevant, and specific enough to guide a full test case.
            Remember, only generate {num_cases} unique ideas.
        """)
        rendered = self._render(prompt, {
            "task_description": task_description,
            "num_cases": str(num_cases),
            "prompt_inputs": prompt_inputs_str,
        })
        messages = [
            {"role": "user", "content": rendered},
            {"role": "assistant", "content": "```json"},
        ]
        text = self._chat(messages, stop_sequences=["```"],
                          system="You are a test scenario designer.", temperature=1.0)
        return json.loads(text)

    def generate_test_case(self, task_description: str, idea: str,
                           prompt_inputs_spec: dict[str, str]) -> dict:
        allowed_keys = ", ".join(f'"{k}"' for k in prompt_inputs_spec)
        example_inputs = "\n".join(f'"{k}": "EXAMPLE", // {v}' for k, v in prompt_inputs_spec.items())
        prompt = dedent("""\
            Generate a single detailed test case for prompt evaluation based on:
            <task_description>{task_description}</task_description>
            <specific_idea>{idea}</specific_idea>
            <allowed_input_keys>{allowed_keys}</allowed_input_keys>

            Output Format:
            ```json
            {{
                "prompt_inputs": {{ {example_inputs} }},
                "solution_criteria": ["criterion 1", "criterion 2"]
            }}
            ```
            REQUIREMENTS: Only use keys: {allowed_keys}. Keep criteria concise.
        """)
        rendered = self._render(prompt, {
            "task_description": task_description, "idea": idea,
            "allowed_keys": allowed_keys, "example_inputs": example_inputs,
        })
        messages = [
            {"role": "user", "content": rendered},
            {"role": "assistant", "content": "```json"},
        ]
        text = self._chat(messages, stop_sequences=["```"],
                          system="You are a test case creator.", temperature=0.7)
        test_case = json.loads(text)
        test_case["task_description"] = task_description
        test_case["scenario"] = idea
        return test_case

    def generate_dataset(self, task_description: str,
                         prompt_inputs_spec: dict[str, str], num_cases: int) -> list[dict]:
        ideas = self.generate_unique_ideas(task_description, prompt_inputs_spec, num_cases)
        dataset = []
        with ThreadPoolExecutor(max_workers=self.max_concurrent) as executor:
            futures = {
                executor.submit(self.generate_test_case, task_description, idea, prompt_inputs_spec): idea
                for idea in ideas
            }
            for future in as_completed(futures):
                dataset.append(future.result())
        return dataset

    def grade_output(self, test_case: dict, output: str, extra_criteria: str | None) -> dict:
        prompt_inputs_str = "\n".join(f'"{k}": "{v}"' for k, v in test_case["prompt_inputs"].items())
        criteria_str = "\n".join(test_case["solution_criteria"])

        extra_section = ""
        if extra_criteria:
            extra_section = f"""
            Mandatory Requirements - ANY VIOLATION MEANS AUTOMATIC FAILURE (score 3 or lower):
            <extra_criteria>{extra_criteria}</extra_criteria>
            """

        eval_prompt = dedent("""\
            Evaluate this AI-generated solution with EXTREME RIGOR.

            <task_description>{task_description}</task_description>
            <task_inputs>{{ {prompt_inputs} }}</task_inputs>
            <solution>{output}</solution>
            <criteria>{criteria}</criteria>
            {extra_section}

            Scoring: 1-3 fails mandatory, 4-6 meets mandatory but weak, 7-8 good, 9-10 excellent.
            Grade ONLY on listed criteria. Output JSON:
            {{"strengths": string[], "weaknesses": string[], "reasoning": string, "score": number}}
        """)
        rendered = self._render(eval_prompt, {
            "task_description": test_case["task_description"],
            "prompt_inputs": prompt_inputs_str,
            "output": output,
            "criteria": criteria_str,
            "extra_section": extra_section,
        })
        messages = [
            {"role": "user", "content": rendered},
            {"role": "assistant", "content": "```json"},
        ]
        text = self._chat(messages, stop_sequences=["```"], temperature=0.0)
        return json.loads(text)

    def evaluate_prompt(self, prompt_template: str, test_cases: list[dict],
                        extra_criteria: str | None = None) -> list[dict]:
        results = []
        with ThreadPoolExecutor(max_workers=self.max_concurrent) as executor:
            futures = {}
            for tc in test_cases:
                # Render the user's prompt template with the test case inputs
                rendered_prompt = self._render(prompt_template, tc["prompt_inputs"])
                # Run the rendered prompt through the LLM
                run_future = executor.submit(
                    self._chat,
                    [{"role": "user", "content": rendered_prompt}],
                )
                futures[run_future] = tc

            for future in as_completed(futures):
                tc = futures[future]
                output = future.result()
                grade = self.grade_output(tc, output, extra_criteria)
                results.append({
                    "output": output,
                    "test_case": tc,
                    "score": grade["score"],
                    "reasoning": grade["reasoning"],
                })
        return results
```

- [ ] **Step 6: Run test to verify it passes**

```bash
pytest tests/test_evaluator_service.py -v
```
Expected: PASS

- [ ] **Step 7: Create DB models for persistence**

```python
# api/prompt_evaluator/prompt_evaluator/db_models.py
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, Text, Float, Integer, JSON
from sqlalchemy.orm import Mapped, mapped_column
from shared.db import Base


class DatasetRecord(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    task_description: Mapped[str] = mapped_column(Text)
    test_cases: Mapped[dict] = mapped_column(JSON)
    num_cases: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class EvaluationRecord(Base):
    __tablename__ = "evaluations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    prompt_template: Mapped[str] = mapped_column(Text)
    results: Mapped[dict] = mapped_column(JSON)
    average_score: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
```

- [ ] **Step 8: Write failing test for router**

```python
# api/prompt_evaluator/tests/test_evaluator_router.py
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    from prompt_evaluator.app import app
    return TestClient(app)


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_generate_dataset_endpoint(client):
    mock_dataset = [
        {"prompt_inputs": {"x": "1"}, "solution_criteria": ["ok"],
         "task_description": "test", "scenario": "scenario1"}
    ]
    with patch("prompt_evaluator.routers.evaluator.service") as mock_svc:
        mock_svc.generate_dataset.return_value = mock_dataset
        response = client.post("/evaluate/generate-dataset", json={
            "task_description": "test task",
            "prompt_inputs_spec": {"variables": {"x": "number"}},
            "num_cases": 1,
        })
    assert response.status_code == 200
    data = response.json()
    assert "dataset_id" in data
    assert len(data["test_cases"]) == 1
```

- [ ] **Step 9: Run test to verify it fails**

```bash
pytest tests/test_evaluator_router.py -v
```
Expected: FAIL — app and router don't exist.

- [ ] **Step 10: Implement router**

```python
# api/prompt_evaluator/prompt_evaluator/routers/__init__.py

# api/prompt_evaluator/prompt_evaluator/routers/evaluator.py
import uuid
from fastapi import APIRouter
from prompt_evaluator.schemas import (
    GenerateDatasetRequest, GenerateDatasetResponse,
    EvaluateRequest, EvaluateResponse, EvaluationResult, TestCase,
)
from prompt_evaluator.service import PromptEvaluatorService

router = APIRouter(prefix="/evaluate", tags=["evaluator"])
service = PromptEvaluatorService()


@router.post("/generate-dataset", response_model=GenerateDatasetResponse)
def generate_dataset(req: GenerateDatasetRequest):
    test_cases = service.generate_dataset(
        task_description=req.task_description,
        prompt_inputs_spec=req.prompt_inputs_spec.variables,
        num_cases=req.num_cases,
    )
    return GenerateDatasetResponse(
        dataset_id=str(uuid.uuid4()),
        test_cases=[TestCase(**tc) for tc in test_cases],
    )


@router.post("/run", response_model=EvaluateResponse)
def run_evaluation(req: EvaluateRequest):
    test_cases = [tc.model_dump() for tc in req.test_cases] if req.test_cases else []
    results = service.evaluate_prompt(
        prompt_template=req.prompt_template,
        test_cases=test_cases,
        extra_criteria=req.extra_criteria,
    )
    avg = sum(r["score"] for r in results) / len(results) if results else 0
    return EvaluateResponse(
        evaluation_id=str(uuid.uuid4()),
        results=[EvaluationResult(**r) for r in results],
        average_score=avg,
    )
```

- [ ] **Step 11: Implement app.py**

```python
# api/prompt_evaluator/prompt_evaluator/app.py
from fastapi import FastAPI
from prompt_evaluator.routers.evaluator import router as evaluator_router

app = FastAPI(
    title="Prompt Evaluator API",
    description="Generates test datasets and evaluates prompt quality",
    version="0.1.0",
)

app.include_router(evaluator_router)


@app.get("/health")
def health():
    return {"status": "healthy", "service": "prompt-evaluator"}
```

- [ ] **Step 12: Run tests to verify they pass**

```bash
pytest tests/ -v
```
Expected: PASS

- [ ] **Step 13: Create Dockerfile**

```dockerfile
# api/prompt_evaluator/Dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY api/shared /app/shared
RUN pip install --no-cache-dir /app/shared

COPY api/prompt_evaluator /app/service
RUN pip install --no-cache-dir --no-deps /app/service && pip install --no-cache-dir fastapi uvicorn[standard] anthropic

EXPOSE 8001
CMD ["uvicorn", "prompt_evaluator.app:app", "--host", "0.0.0.0", "--port", "8001"]
```

- [ ] **Step 14: Commit**

```bash
git add api/prompt_evaluator/
git commit -m "feat: prompt evaluator API service with dataset generation and evaluation"
```

---

## Task 4: Prompt Helper API Service

**Files:**
- Create: `api/prompt_helper/pyproject.toml`
- Create: `api/prompt_helper/Dockerfile`
- Create: `api/prompt_helper/prompt_helper/__init__.py`
- Create: `api/prompt_helper/prompt_helper/app.py`
- Create: `api/prompt_helper/prompt_helper/schemas.py`
- Create: `api/prompt_helper/prompt_helper/service.py`
- Create: `api/prompt_helper/prompt_helper/routers/__init__.py`
- Create: `api/prompt_helper/prompt_helper/routers/helper.py`
- Create: `api/prompt_helper/tests/__init__.py`
- Create: `api/prompt_helper/tests/test_helper_service.py`
- Create: `api/prompt_helper/tests/test_helper_router.py`

### Steps

- [ ] **Step 1: Create pyproject.toml**

```toml
[project]
name = "prompt-helper"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "anthropic>=0.40",
    "mcp-orchestrator-shared",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "httpx>=0.27", "pytest-asyncio>=0.23"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["prompt_helper"]
```

- [ ] **Step 2: Create schemas**

```python
# api/prompt_helper/prompt_helper/schemas.py
from pydantic import BaseModel


class AnalyzeRequest(BaseModel):
    prompt: str
    context: str | None = None  # optional context about intended use


class AnalyzeResponse(BaseModel):
    clarity_score: float       # 1-10
    specificity_score: float   # 1-10
    overall_score: float       # 1-10
    issues: list[str]
    suggestions: list[str]


class SuggestRequest(BaseModel):
    prompt: str
    context: str | None = None
    num_variants: int = 3


class SuggestResponse(BaseModel):
    original_prompt: str
    suggested_prompts: list[str]
    rationale: list[str]  # one rationale per suggested prompt
```

- [ ] **Step 3: Write failing test for helper service**

```python
# api/prompt_helper/tests/__init__.py

# api/prompt_helper/tests/test_helper_service.py
from unittest.mock import MagicMock, patch


def test_analyze_prompt_returns_scores():
    from prompt_helper.service import PromptHelperService

    mock_response = MagicMock()
    mock_response.content = [MagicMock(text="""{
        "clarity_score": 7,
        "specificity_score": 5,
        "overall_score": 6,
        "issues": ["too vague"],
        "suggestions": ["add constraints"]
    }""")]

    with patch("prompt_helper.service.client") as mock_client:
        mock_client.messages.create.return_value = mock_response
        svc = PromptHelperService()
        result = svc.analyze_prompt("Tell me about dogs")
    assert result["clarity_score"] == 7
    assert "issues" in result


def test_suggest_prompts_returns_variants():
    from prompt_helper.service import PromptHelperService

    mock_response = MagicMock()
    mock_response.content = [MagicMock(text="""{
        "suggested_prompts": ["improved 1", "improved 2"],
        "rationale": ["reason 1", "reason 2"]
    }""")]

    with patch("prompt_helper.service.client") as mock_client:
        mock_client.messages.create.return_value = mock_response
        svc = PromptHelperService()
        result = svc.suggest_prompts("Tell me about dogs", num_variants=2)
    assert len(result["suggested_prompts"]) == 2
    assert len(result["rationale"]) == 2
```

- [ ] **Step 4: Run test to verify it fails**

```bash
cd /Users/family/Desktop/Code/mcp-orchestrator/api/prompt_helper
pip install -e ".[dev]" -e "../shared" && pytest tests/test_helper_service.py -v
```
Expected: FAIL

- [ ] **Step 5: Implement service.py**

```python
# api/prompt_helper/prompt_helper/__init__.py

# api/prompt_helper/prompt_helper/service.py
import json
from textwrap import dedent
from anthropic import Anthropic

client = Anthropic()
MODEL = "claude-haiku-4-5"


class PromptHelperService:
    def __init__(self, model: str = MODEL):
        self.model = model

    def _chat(self, messages: list, system: str | None = None,
              temperature: float = 0.3, stop_sequences: list[str] | None = None) -> str:
        params = {"model": self.model, "max_tokens": 2000, "messages": messages, "temperature": temperature}
        if system:
            params["system"] = system
        if stop_sequences:
            params["stop_sequences"] = stop_sequences
        response = client.messages.create(**params)
        return response.content[0].text

    def analyze_prompt(self, prompt: str, context: str | None = None) -> dict:
        context_section = f"\n<context>{context}</context>" if context else ""
        analysis_prompt = dedent(f"""\
            Analyze this prompt for clarity, specificity, and overall quality.

            <prompt>{prompt}</prompt>{context_section}

            Score each dimension 1-10. Identify specific issues and actionable suggestions.
            Respond as JSON:
            {{
                "clarity_score": number,
                "specificity_score": number,
                "overall_score": number,
                "issues": ["issue1", ...],
                "suggestions": ["suggestion1", ...]
            }}
        """)
        messages = [
            {"role": "user", "content": analysis_prompt},
            {"role": "assistant", "content": "```json"},
        ]
        text = self._chat(messages, stop_sequences=["```"],
                          system="You are an expert prompt engineer. Be direct and specific.")
        return json.loads(text)

    def suggest_prompts(self, prompt: str, context: str | None = None,
                        num_variants: int = 3) -> dict:
        context_section = f"\n<context>{context}</context>" if context else ""
        suggest_prompt = dedent(f"""\
            Given this prompt, generate {num_variants} improved variants.

            <original_prompt>{prompt}</original_prompt>{context_section}

            Each variant should fix a different weakness or optimize for a different quality.
            Respond as JSON:
            {{
                "suggested_prompts": ["variant1", "variant2", ...],
                "rationale": ["why this is better 1", "why this is better 2", ...]
            }}
        """)
        messages = [
            {"role": "user", "content": suggest_prompt},
            {"role": "assistant", "content": "```json"},
        ]
        text = self._chat(messages, stop_sequences=["```"],
                          system="You are an expert prompt engineer. Generate clearly improved prompt variants.")
        return json.loads(text)
```

- [ ] **Step 6: Run test to verify it passes**

```bash
pytest tests/test_helper_service.py -v
```
Expected: PASS

- [ ] **Step 7: Write failing test for router**

```python
# api/prompt_helper/tests/test_helper_router.py
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    from prompt_helper.app import app
    return TestClient(app)


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "prompt-helper"


def test_analyze_endpoint(client):
    mock_result = {
        "clarity_score": 7, "specificity_score": 5, "overall_score": 6,
        "issues": ["vague"], "suggestions": ["be specific"],
    }
    with patch("prompt_helper.routers.helper.service") as mock_svc:
        mock_svc.analyze_prompt.return_value = mock_result
        response = client.post("/helper/analyze", json={"prompt": "test prompt"})
    assert response.status_code == 200
    assert response.json()["clarity_score"] == 7


def test_suggest_endpoint(client):
    mock_result = {
        "suggested_prompts": ["better 1", "better 2"],
        "rationale": ["reason 1", "reason 2"],
    }
    with patch("prompt_helper.routers.helper.service") as mock_svc:
        mock_svc.suggest_prompts.return_value = mock_result
        response = client.post("/helper/suggest", json={
            "prompt": "test", "num_variants": 2,
        })
    assert response.status_code == 200
    assert len(response.json()["suggested_prompts"]) == 2
```

- [ ] **Step 8: Run test to verify it fails**

```bash
pytest tests/test_helper_router.py -v
```
Expected: FAIL

- [ ] **Step 9: Implement router and app**

```python
# api/prompt_helper/prompt_helper/routers/__init__.py

# api/prompt_helper/prompt_helper/routers/helper.py
from fastapi import APIRouter
from prompt_helper.schemas import (
    AnalyzeRequest, AnalyzeResponse,
    SuggestRequest, SuggestResponse,
)
from prompt_helper.service import PromptHelperService

router = APIRouter(prefix="/helper", tags=["helper"])
service = PromptHelperService()


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_prompt(req: AnalyzeRequest):
    result = service.analyze_prompt(prompt=req.prompt, context=req.context)
    return AnalyzeResponse(**result)


@router.post("/suggest", response_model=SuggestResponse)
def suggest_prompts(req: SuggestRequest):
    result = service.suggest_prompts(
        prompt=req.prompt, context=req.context, num_variants=req.num_variants,
    )
    return SuggestResponse(original_prompt=req.prompt, **result)
```

```python
# api/prompt_helper/prompt_helper/app.py
from fastapi import FastAPI
from prompt_helper.routers.helper import router as helper_router

app = FastAPI(
    title="Prompt Helper API",
    description="Analyzes prompts and suggests improvements",
    version="0.1.0",
)

app.include_router(helper_router)


@app.get("/health")
def health():
    return {"status": "healthy", "service": "prompt-helper"}
```

- [ ] **Step 10: Run tests to verify they pass**

```bash
pytest tests/ -v
```
Expected: PASS

- [ ] **Step 11: Create Dockerfile**

```dockerfile
# api/prompt_helper/Dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY api/shared /app/shared
RUN pip install --no-cache-dir /app/shared

COPY api/prompt_helper /app/service
RUN pip install --no-cache-dir --no-deps /app/service && pip install --no-cache-dir fastapi uvicorn[standard] anthropic

EXPOSE 8002
CMD ["uvicorn", "prompt_helper.app:app", "--host", "0.0.0.0", "--port", "8002"]
```

- [ ] **Step 12: Commit**

```bash
git add api/prompt_helper/
git commit -m "feat: prompt helper API service with analyze and suggest endpoints"
```

---

## Task 5: MCP Gateway with OpenAPI Auto-Discovery

**Files:**
- Create: `mcp/gateway/pyproject.toml`
- Create: `mcp/gateway/Dockerfile`
- Create: `mcp/gateway/gateway/__init__.py`
- Create: `mcp/gateway/gateway/server.py`
- Create: `mcp/gateway/gateway/discovery.py`
- Create: `mcp/gateway/gateway/tool_builder.py`
- Create: `mcp/gateway/tests/__init__.py`
- Create: `mcp/gateway/tests/test_discovery.py`
- Create: `mcp/gateway/tests/test_tool_builder.py`

### Steps

- [ ] **Step 1: Create pyproject.toml**

```toml
[project]
name = "mcp-gateway"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastmcp>=2.0",
    "httpx>=0.27",
    "mcp-orchestrator-shared",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "pytest-asyncio>=0.23", "respx>=0.22"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["gateway"]
```

- [ ] **Step 2: Write failing test for tool_builder**

```python
# mcp/gateway/tests/__init__.py

# mcp/gateway/tests/test_tool_builder.py

SAMPLE_OPENAPI = {
    "openapi": "3.1.0",
    "info": {"title": "Prompt Helper API", "version": "0.1.0"},
    "paths": {
        "/helper/analyze": {
            "post": {
                "summary": "Analyze Prompt",
                "operationId": "analyze_prompt_helper_analyze_post",
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {"$ref": "#/components/schemas/AnalyzeRequest"}
                        }
                    },
                },
                "responses": {"200": {"description": "Successful Response"}},
            }
        },
        "/health": {
            "get": {
                "summary": "Health",
                "operationId": "health_health_get",
                "responses": {"200": {"description": "Successful Response"}},
            }
        },
    },
    "components": {
        "schemas": {
            "AnalyzeRequest": {
                "type": "object",
                "properties": {
                    "prompt": {"type": "string", "title": "Prompt"},
                    "context": {"type": "string", "title": "Context", "default": None},
                },
                "required": ["prompt"],
                "title": "AnalyzeRequest",
            }
        }
    },
}


def test_extract_tool_definitions():
    from gateway.tool_builder import extract_tool_definitions

    tools = extract_tool_definitions(SAMPLE_OPENAPI, service_name="prompt-helper")
    # Should skip /health endpoint
    assert len(tools) == 1
    tool = tools[0]
    assert tool["name"] == "prompt_helper__analyze_prompt"
    assert tool["method"] == "POST"
    assert tool["path"] == "/helper/analyze"
    assert "prompt" in tool["input_schema"]["properties"]


def test_skip_health_endpoints():
    from gateway.tool_builder import extract_tool_definitions

    tools = extract_tool_definitions(SAMPLE_OPENAPI, service_name="prompt-helper")
    names = [t["name"] for t in tools]
    assert not any("health" in n for n in names)


def test_make_tool_name_strips_path_and_method():
    from gateway.tool_builder import make_tool_name

    # FastAPI generates: {func_name}_{path_segments}_{method}
    # We want: {service_prefix}__{func_name}
    assert make_tool_name(
        "prompt-helper", "analyze_prompt_helper_analyze_post", "/helper/analyze"
    ) == "prompt_helper__analyze_prompt"

    assert make_tool_name(
        "prompt-evaluator", "generate_dataset_evaluate_generate_dataset_post", "/evaluate/generate-dataset"
    ) == "prompt_evaluator__generate_dataset"

    assert make_tool_name(
        "my-svc", "do_thing_do_thing_post", "/do-thing"
    ) == "my_svc__do_thing"
```

- [ ] **Step 3: Run test to verify it fails**

```bash
cd /Users/family/Desktop/Code/mcp-orchestrator/mcp/gateway
pip install -e ".[dev]" -e "../../api/shared" && pytest tests/test_tool_builder.py -v
```
Expected: FAIL

- [ ] **Step 4: Implement tool_builder.py**

```python
# mcp/gateway/gateway/__init__.py

# mcp/gateway/gateway/tool_builder.py
import re

SKIP_PATHS = {"/health", "/openapi.json", "/docs", "/redoc"}


def make_tool_name(service_name: str, operation_id: str, path: str = "") -> str:
    """Convert service name + OpenAPI operationId + path → clean MCP tool name.

    FastAPI generates operationIds as: {func_name}_{path_segments}_{method}
    We extract just the function name and prefix with the service name.

    Example: ("prompt-helper", "analyze_prompt_helper_analyze_post", "/helper/analyze")
             → "prompt_helper__analyze_prompt"
    """
    prefix = service_name.replace("-", "_")

    # Strip trailing _<method> (e.g., _post, _get)
    clean = re.sub(r"_(get|post|put|patch|delete)$", "", operation_id)

    # Build the path suffix that FastAPI appends to the function name
    # "/helper/analyze" → "helper_analyze", "/evaluate/generate-dataset" → "evaluate_generate_dataset"
    if path:
        path_suffix = "_" + re.sub(r"[^a-zA-Z0-9]+", "_", path.strip("/")).strip("_")
        path_suffix = path_suffix.replace("-", "_")
        # Strip the path suffix from the end to recover the function name
        if clean.endswith(path_suffix):
            clean = clean[: -len(path_suffix)]

    # Remove trailing underscores
    clean = clean.rstrip("_")

    if not clean:
        clean = operation_id  # fallback

    return f"{prefix}__{clean}"


def resolve_ref(ref: str, openapi_spec: dict) -> dict:
    """Resolve a $ref pointer like '#/components/schemas/Foo'."""
    path = ref.lstrip("#/").split("/")
    node = openapi_spec
    for segment in path:
        node = node[segment]
    return node


def extract_input_schema(operation: dict, openapi_spec: dict) -> dict:
    """Extract a JSON Schema for the tool's input from the OpenAPI operation."""
    body = operation.get("requestBody", {})
    content = body.get("content", {})
    json_schema = content.get("application/json", {}).get("schema", {})

    if "$ref" in json_schema:
        json_schema = resolve_ref(json_schema["$ref"], openapi_spec)

    # For GET endpoints with query parameters
    if not json_schema and "parameters" in operation:
        props = {}
        required = []
        for param in operation["parameters"]:
            if param.get("in") == "query":
                props[param["name"]] = param.get("schema", {"type": "string"})
                if param.get("required"):
                    required.append(param["name"])
        json_schema = {"type": "object", "properties": props}
        if required:
            json_schema["required"] = required

    return json_schema if json_schema else {"type": "object", "properties": {}}


def extract_tool_definitions(openapi_spec: dict, service_name: str) -> list[dict]:
    """Parse an OpenAPI spec and return a list of tool definitions."""
    tools = []
    paths = openapi_spec.get("paths", {})

    for path, methods in paths.items():
        if path in SKIP_PATHS:
            continue

        for method, operation in methods.items():
            if method not in ("get", "post", "put", "patch", "delete"):
                continue

            operation_id = operation.get("operationId", "")
            if not operation_id:
                continue

            tool_name = make_tool_name(service_name, operation_id, path)
            description = operation.get("summary", "") or operation.get("description", tool_name)
            input_schema = extract_input_schema(operation, openapi_spec)

            tools.append({
                "name": tool_name,
                "description": description,
                "method": method.upper(),
                "path": path,
                "input_schema": input_schema,
            })

    return tools
```

- [ ] **Step 5: Run test to verify it passes**

```bash
pytest tests/test_tool_builder.py -v
```
Expected: PASS

- [ ] **Step 6: Write failing test for discovery**

```python
# mcp/gateway/tests/test_discovery.py
import pytest
import httpx
import respx

MOCK_OPENAPI = {
    "openapi": "3.1.0",
    "info": {"title": "Test API", "version": "0.1.0"},
    "paths": {
        "/do-something": {
            "post": {
                "summary": "Do Something",
                "operationId": "do_something_post",
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {"input": {"type": "string"}},
                                "required": ["input"],
                            }
                        }
                    },
                },
                "responses": {"200": {"description": "OK"}},
            }
        }
    },
}


@pytest.mark.asyncio
@respx.mock
async def test_discover_services():
    respx.get("http://test-svc:8000/openapi.json").mock(
        return_value=httpx.Response(200, json=MOCK_OPENAPI)
    )

    from gateway.discovery import discover_services

    service_urls = ["http://test-svc:8000"]
    tools = await discover_services(service_urls)
    assert len(tools) == 1
    assert tools[0]["name"] == "test_svc__do_something"
    assert tools[0]["base_url"] == "http://test-svc:8000"


@pytest.mark.asyncio
@respx.mock
async def test_discover_skips_unreachable_services():
    respx.get("http://down-svc:8000/openapi.json").mock(side_effect=httpx.ConnectError("refused"))

    from gateway.discovery import discover_services

    tools = await discover_services(["http://down-svc:8000"])
    assert tools == []
```

- [ ] **Step 7: Run test to verify it fails**

```bash
pytest tests/test_discovery.py -v
```
Expected: FAIL

- [ ] **Step 8: Implement discovery.py**

```python
# mcp/gateway/gateway/discovery.py
import logging
import httpx
from gateway.tool_builder import extract_tool_definitions

logger = logging.getLogger(__name__)


def _service_name_from_url(url: str) -> str:
    """Extract a service name from URL. e.g. http://prompt-helper:8002 → prompt-helper"""
    from urllib.parse import urlparse
    host = urlparse(url).hostname or "unknown"
    # Strip port-like suffixes, keep the service name
    return host.split(".")[0]


async def fetch_openapi(client: httpx.AsyncClient, base_url: str) -> dict | None:
    """Fetch /openapi.json from a service. Returns None on failure."""
    try:
        response = await client.get(f"{base_url}/openapi.json", timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.warning(f"Failed to fetch OpenAPI from {base_url}: {e}")
        return None


async def discover_services(service_urls: list[str]) -> list[dict]:
    """Discover all tools from all registered API services via OpenAPI introspection."""
    all_tools = []

    async with httpx.AsyncClient() as client:
        for url in service_urls:
            spec = await fetch_openapi(client, url)
            if spec is None:
                continue

            service_name = _service_name_from_url(url)
            tools = extract_tool_definitions(spec, service_name)

            # Attach base_url so the gateway knows where to forward requests
            for tool in tools:
                tool["base_url"] = url

            all_tools.extend(tools)
            logger.info(f"Discovered {len(tools)} tools from {service_name} ({url})")

    return all_tools
```

- [ ] **Step 9: Run test to verify it passes**

```bash
pytest tests/test_discovery.py -v
```
Expected: PASS

- [ ] **Step 10: Implement server.py (FastMCP gateway)**

```python
# mcp/gateway/gateway/server.py
import os
import json
import asyncio
import logging
import httpx
from fastmcp import FastMCP
from gateway.discovery import discover_services

logger = logging.getLogger(__name__)

mcp = FastMCP(
    name="MCP Orchestrator Gateway",
    instructions="Auto-discovered tool gateway. All tools are proxied to their respective API services.",
)

# Global registry of discovered tools
_tool_registry: dict[str, dict] = {}


async def _call_api(tool_def: dict, arguments: dict) -> dict:
    """Forward an MCP tool call to the corresponding API endpoint."""
    url = f"{tool_def['base_url']}{tool_def['path']}"
    method = tool_def["method"]

    async with httpx.AsyncClient() as client:
        if method == "GET":
            response = await client.get(url, params=arguments, timeout=60)
        else:
            response = await client.request(method, url, json=arguments, timeout=60)

        response.raise_for_status()
        return response.json()


def _register_tool(tool_def: dict):
    """Dynamically register a single tool on the FastMCP server."""
    name = tool_def["name"]
    description = tool_def["description"]
    _tool_registry[name] = tool_def

    # Create a closure that captures this specific tool_def
    async def tool_handler(**kwargs):
        return await _call_api(_tool_registry[name], kwargs)

    # Set function metadata for FastMCP
    tool_handler.__name__ = name
    tool_handler.__doc__ = description

    # Register with FastMCP using the input schema annotations
    input_schema = tool_def.get("input_schema", {})
    properties = input_schema.get("properties", {})

    # Build parameter annotations dynamically
    annotations = {}
    for param_name, param_schema in properties.items():
        param_type = param_schema.get("type", "string")
        type_map = {"string": str, "integer": int, "number": float, "boolean": bool, "array": list, "object": dict}
        annotations[param_name] = type_map.get(param_type, str)
    tool_handler.__annotations__ = annotations

    mcp.tool(name=name, description=description)(tool_handler)


async def startup():
    """Discover all services and register their tools."""
    service_urls_str = os.environ.get("SERVICE_URLS", "")
    if not service_urls_str:
        logger.warning("SERVICE_URLS not set — no services to discover")
        return

    service_urls = [u.strip() for u in service_urls_str.split(",") if u.strip()]
    logger.info(f"Discovering tools from {len(service_urls)} service(s)...")

    tools = await discover_services(service_urls)
    for tool_def in tools:
        _register_tool(tool_def)

    logger.info(f"Registered {len(tools)} tool(s) total")


# Register a built-in tool that lists all discovered tools
@mcp.tool()
def list_tools() -> str:
    """List all auto-discovered tools available through this gateway."""
    tool_list = []
    for name, tool_def in _tool_registry.items():
        tool_list.append({
            "name": name,
            "description": tool_def["description"],
            "method": tool_def["method"],
            "path": tool_def["path"],
            "service": tool_def["base_url"],
        })
    return json.dumps(tool_list, indent=2)


def main():
    """Entry point — discover services then run the MCP server."""
    asyncio.run(startup())
    mcp.run()


if __name__ == "__main__":
    main()
```

- [ ] **Step 11: Create Dockerfile**

```dockerfile
# mcp/gateway/Dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY api/shared /app/shared
RUN pip install --no-cache-dir /app/shared

COPY mcp/gateway /app/gateway-pkg
RUN pip install --no-cache-dir --no-deps /app/gateway-pkg && pip install --no-cache-dir fastmcp httpx

EXPOSE 8100
ENV SERVICE_URLS=""
CMD ["python", "-m", "gateway.server"]
```

- [ ] **Step 12: Commit**

```bash
git add mcp/gateway/
git commit -m "feat: MCP gateway with OpenAPI auto-discovery and dynamic tool registration"
```

---

## Task 6: Infrastructure — Docker Compose, Caddy, Kubernetes

**Files:**
- Create: `docker-compose.yml`
- Create: `infra/caddy/Caddyfile`
- Create: `infra/k8s/namespace.yaml`
- Create: `infra/k8s/postgres/deployment.yaml`
- Create: `infra/k8s/postgres/service.yaml`
- Create: `infra/k8s/postgres/pvc.yaml`
- Create: `infra/k8s/caddy/deployment.yaml`
- Create: `infra/k8s/caddy/service.yaml`
- Create: `infra/k8s/caddy/configmap.yaml`
- Create: `infra/k8s/secrets/secrets-template.yaml`
- Create: `infra/k8s/api/prompt-evaluator.yaml`
- Create: `infra/k8s/api/prompt-helper.yaml`
- Create: `infra/k8s/mcp/gateway.yaml`
- Create: `infra/azure-devops/azure-pipelines.yml`

### Steps

- [ ] **Step 1: Create docker-compose.yml**

```yaml
# docker-compose.yml
services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: mcp_orchestrator
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./db/init.sql:/docker-entrypoint-initdb.d/init.sql

  prompt-evaluator:
    build:
      context: .
      dockerfile: api/prompt_evaluator/Dockerfile
    environment:
      DATABASE_URL: postgresql+psycopg://postgres:postgres@postgres:5432/mcp_orchestrator
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
    ports:
      - "8001:8001"
    depends_on:
      - postgres

  prompt-helper:
    build:
      context: .
      dockerfile: api/prompt_helper/Dockerfile
    environment:
      DATABASE_URL: postgresql+psycopg://postgres:postgres@postgres:5432/mcp_orchestrator
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
    ports:
      - "8002:8002"
    depends_on:
      - postgres

  mcp-gateway:
    build:
      context: .
      dockerfile: mcp/gateway/Dockerfile
    environment:
      SERVICE_URLS: http://prompt-evaluator:8001,http://prompt-helper:8002
      DATABASE_URL: postgresql+psycopg://postgres:postgres@postgres:5432/mcp_orchestrator
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
    ports:
      - "8100:8100"
    depends_on:
      - prompt-evaluator
      - prompt-helper

  caddy:
    image: caddy:2-alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./infra/caddy/Caddyfile:/etc/caddy/Caddyfile
      - caddy_data:/data
      - caddy_config:/config
    depends_on:
      - prompt-evaluator
      - prompt-helper
      - mcp-gateway

volumes:
  pgdata:
  caddy_data:
  caddy_config:
```

- [ ] **Step 2: Create Caddyfile**

```caddyfile
# infra/caddy/Caddyfile
{$CADDY_DOMAIN:localhost} {
    # API services
    handle /evaluate/* {
        reverse_proxy prompt-evaluator:8001
    }

    handle /helper/* {
        reverse_proxy prompt-helper:8002
    }

    # Health checks
    handle /services/prompt-evaluator/health {
        reverse_proxy prompt-evaluator:8001 {
            rewrite /health
        }
    }

    handle /services/prompt-helper/health {
        reverse_proxy prompt-helper:8002 {
            rewrite /health
        }
    }

    # MCP gateway
    handle /mcp/* {
        reverse_proxy mcp-gateway:8100
    }

    # OpenAPI docs passthrough
    handle /services/prompt-evaluator/openapi.json {
        reverse_proxy prompt-evaluator:8001 {
            rewrite /openapi.json
        }
    }

    handle /services/prompt-helper/openapi.json {
        reverse_proxy prompt-helper:8002 {
            rewrite /openapi.json
        }
    }
}
```

- [ ] **Step 3: Create Kubernetes namespace**

```yaml
# infra/k8s/namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: mcp-orchestrator
```

- [ ] **Step 4: Create PostgreSQL K8s manifests**

```yaml
# infra/k8s/postgres/pvc.yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: postgres-pvc
  namespace: mcp-orchestrator
spec:
  accessModes: [ReadWriteOnce]
  resources:
    requests:
      storage: 10Gi
  storageClassName: managed-premium
```

```yaml
# infra/k8s/postgres/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: postgres
  namespace: mcp-orchestrator
spec:
  replicas: 1
  selector:
    matchLabels:
      app: postgres
  template:
    metadata:
      labels:
        app: postgres
    spec:
      containers:
        - name: postgres
          image: pgvector/pgvector:pg16
          ports:
            - containerPort: 5432
          env:
            - name: POSTGRES_USER
              valueFrom:
                secretKeyRef:
                  name: postgres-secret
                  key: username
            - name: POSTGRES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: postgres-secret
                  key: password
            - name: POSTGRES_DB
              value: mcp_orchestrator
          volumeMounts:
            - name: postgres-storage
              mountPath: /var/lib/postgresql/data
      volumes:
        - name: postgres-storage
          persistentVolumeClaim:
            claimName: postgres-pvc
```

```yaml
# infra/k8s/postgres/service.yaml
apiVersion: v1
kind: Service
metadata:
  name: postgres
  namespace: mcp-orchestrator
spec:
  selector:
    app: postgres
  ports:
    - port: 5432
      targetPort: 5432
  type: ClusterIP
```

- [ ] **Step 5: Create K8s Secrets template**

> **Note:** Do NOT commit real secrets. This template shows what must be created manually per environment.

```yaml
# infra/k8s/secrets/secrets-template.yaml
# DO NOT commit with real values — create secrets manually:
#   kubectl create secret generic postgres-secret \
#     --from-literal=username=postgres \
#     --from-literal=password=YOUR_PASSWORD \
#     -n mcp-orchestrator
#
#   kubectl create secret generic app-secrets \
#     --from-literal=database-url='postgresql+psycopg://...' \
#     --from-literal=anthropic-api-key='sk-ant-...' \
#     -n mcp-orchestrator

apiVersion: v1
kind: Secret
metadata:
  name: postgres-secret
  namespace: mcp-orchestrator
type: Opaque
stringData:
  username: REPLACE_ME
  password: REPLACE_ME
---
apiVersion: v1
kind: Secret
metadata:
  name: app-secrets
  namespace: mcp-orchestrator
type: Opaque
stringData:
  database-url: REPLACE_ME
  anthropic-api-key: REPLACE_ME
```

- [ ] **Step 6: Create API service K8s manifests**

```yaml
# infra/k8s/api/prompt-evaluator.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: prompt-evaluator
  namespace: mcp-orchestrator
spec:
  replicas: 2
  selector:
    matchLabels:
      app: prompt-evaluator
  template:
    metadata:
      labels:
        app: prompt-evaluator
    spec:
      containers:
        - name: prompt-evaluator
          image: mcporchestrator.azurecr.io/prompt-evaluator:latest
          ports:
            - containerPort: 8001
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
              port: 8001
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health
              port: 8001
            initialDelaySeconds: 15
            periodSeconds: 20
---
apiVersion: v1
kind: Service
metadata:
  name: prompt-evaluator
  namespace: mcp-orchestrator
spec:
  selector:
    app: prompt-evaluator
  ports:
    - port: 8001
      targetPort: 8001
  type: ClusterIP
```

```yaml
# infra/k8s/api/prompt-helper.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: prompt-helper
  namespace: mcp-orchestrator
spec:
  replicas: 2
  selector:
    matchLabels:
      app: prompt-helper
  template:
    metadata:
      labels:
        app: prompt-helper
    spec:
      containers:
        - name: prompt-helper
          image: mcporchestrator.azurecr.io/prompt-helper:latest
          ports:
            - containerPort: 8002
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
              port: 8002
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health
              port: 8002
            initialDelaySeconds: 15
            periodSeconds: 20
---
apiVersion: v1
kind: Service
metadata:
  name: prompt-helper
  namespace: mcp-orchestrator
spec:
  selector:
    app: prompt-helper
  ports:
    - port: 8002
      targetPort: 8002
  type: ClusterIP
```

- [ ] **Step 6: Create MCP gateway K8s manifest**

```yaml
# infra/k8s/mcp/gateway.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: mcp-gateway
  namespace: mcp-orchestrator
spec:
  replicas: 1
  selector:
    matchLabels:
      app: mcp-gateway
  template:
    metadata:
      labels:
        app: mcp-gateway
    spec:
      containers:
        - name: mcp-gateway
          image: mcporchestrator.azurecr.io/mcp-gateway:latest
          ports:
            - containerPort: 8100
          env:
            - name: SERVICE_URLS
              value: "http://prompt-evaluator:8001,http://prompt-helper:8002"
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
---
apiVersion: v1
kind: Service
metadata:
  name: mcp-gateway
  namespace: mcp-orchestrator
spec:
  selector:
    app: mcp-gateway
  ports:
    - port: 8100
      targetPort: 8100
  type: ClusterIP
```

- [ ] **Step 8: Create Caddy K8s manifests**

```yaml
# infra/k8s/caddy/configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: caddy-config
  namespace: mcp-orchestrator
data:
  Caddyfile: |
    :80 {
        handle /evaluate/* {
            reverse_proxy prompt-evaluator:8001
        }
        handle /helper/* {
            reverse_proxy prompt-helper:8002
        }
        handle /mcp/* {
            reverse_proxy mcp-gateway:8100
        }
        handle /services/prompt-evaluator/health {
            reverse_proxy prompt-evaluator:8001 {
                rewrite /health
            }
        }
        handle /services/prompt-helper/health {
            reverse_proxy prompt-helper:8002 {
                rewrite /health
            }
        }
    }
```

```yaml
# infra/k8s/caddy/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: caddy
  namespace: mcp-orchestrator
spec:
  replicas: 1
  selector:
    matchLabels:
      app: caddy
  template:
    metadata:
      labels:
        app: caddy
    spec:
      containers:
        - name: caddy
          image: caddy:2-alpine
          ports:
            - containerPort: 80
            - containerPort: 443
          volumeMounts:
            - name: caddy-config
              mountPath: /etc/caddy/Caddyfile
              subPath: Caddyfile
      volumes:
        - name: caddy-config
          configMap:
            name: caddy-config
---
# infra/k8s/caddy/service.yaml
apiVersion: v1
kind: Service
metadata:
  name: caddy
  namespace: mcp-orchestrator
spec:
  selector:
    app: caddy
  ports:
    - name: http
      port: 80
      targetPort: 80
    - name: https
      port: 443
      targetPort: 443
  type: LoadBalancer
```

- [ ] **Step 9: Create Azure DevOps pipeline**

```yaml
# infra/azure-devops/azure-pipelines.yml
trigger:
  branches:
    include:
      - main

variables:
  acrName: 'mcporchestrator'  # Replace with actual ACR name
  aksCluster: 'mcp-aks'       # Replace with actual AKS cluster name
  aksResourceGroup: 'mcp-rg'  # Replace with actual resource group
  namespace: 'mcp-orchestrator'

stages:
  - stage: Build
    displayName: 'Build & Push Images'
    jobs:
      - job: BuildImages
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - task: Docker@2
            displayName: 'Login to ACR'
            inputs:
              command: login
              containerRegistry: '$(acrName)'

          - script: |
              docker build -t $(acrName).azurecr.io/prompt-evaluator:$(Build.BuildId) -f api/prompt_evaluator/Dockerfile .
              docker build -t $(acrName).azurecr.io/prompt-helper:$(Build.BuildId) -f api/prompt_helper/Dockerfile .
              docker build -t $(acrName).azurecr.io/mcp-gateway:$(Build.BuildId) -f mcp/gateway/Dockerfile .
            displayName: 'Build Docker images'

          - script: |
              docker push $(acrName).azurecr.io/prompt-evaluator:$(Build.BuildId)
              docker push $(acrName).azurecr.io/prompt-helper:$(Build.BuildId)
              docker push $(acrName).azurecr.io/mcp-gateway:$(Build.BuildId)
            displayName: 'Push to ACR'

  - stage: Test
    displayName: 'Run Tests'
    dependsOn: []
    jobs:
      - job: UnitTests
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - task: UsePythonVersion@0
            inputs:
              versionSpec: '3.12'

          - script: |
              pip install -e api/shared[dev]
              pip install -e api/prompt_evaluator[dev]
              pip install -e api/prompt_helper[dev]
              pip install -e mcp/gateway[dev]
              pytest api/ mcp/ --junitxml=test-results.xml -v
            displayName: 'Run unit tests'

          - task: PublishTestResults@2
            inputs:
              testResultsFiles: 'test-results.xml'

  - stage: Deploy
    displayName: 'Deploy to AKS'
    dependsOn: [Build, Test]
    condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))
    jobs:
      - job: DeployToAKS
        pool:
          vmImage: 'ubuntu-latest'
        steps:
          - task: KubernetesManifest@1
            displayName: 'Deploy to AKS'
            inputs:
              action: deploy
              kubernetesServiceConnection: '$(aksCluster)'
              namespace: '$(namespace)'
              manifests: |
                infra/k8s/namespace.yaml
                infra/k8s/postgres/
                infra/k8s/api/
                infra/k8s/mcp/
                infra/k8s/caddy/
              containers: |
                $(acrName).azurecr.io/prompt-evaluator:$(Build.BuildId)
                $(acrName).azurecr.io/prompt-helper:$(Build.BuildId)
                $(acrName).azurecr.io/mcp-gateway:$(Build.BuildId)
```

- [ ] **Step 10: Validate docker-compose configuration**

```bash
docker compose config --quiet
```
Expected: No errors. If docker compose is not installed, this step can be skipped.

- [ ] **Step 11: Commit**

```bash
git add docker-compose.yml infra/
git commit -m "feat: infrastructure — docker-compose, Caddy, K8s manifests, Azure DevOps pipeline"
```

---

## Task 7: Integration Test — End-to-End with Docker Compose

**Files:**
- Create: `tests/__init__.py`
- Create: `tests/test_integration.py`

### Steps

- [ ] **Step 1: Write integration test**

```python
# tests/test_integration.py
"""
Integration test — requires docker-compose up.
Run: docker compose up -d && pytest tests/test_integration.py -v
"""
import os
import pytest
import httpx

BASE = os.environ.get("CADDY_BASE_URL", "http://localhost")

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_INTEGRATION") != "1",
    reason="Set RUN_INTEGRATION=1 and docker compose up first",
)


@pytest.mark.asyncio
async def test_prompt_evaluator_health():
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{BASE}/services/prompt-evaluator/health")
    assert r.status_code == 200
    assert r.json()["service"] == "prompt-evaluator"


@pytest.mark.asyncio
async def test_prompt_helper_health():
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{BASE}/services/prompt-helper/health")
    assert r.status_code == 200
    assert r.json()["service"] == "prompt-helper"


@pytest.mark.asyncio
async def test_prompt_helper_analyze():
    async with httpx.AsyncClient() as client:
        r = await client.post(f"{BASE}/helper/analyze", json={
            "prompt": "Tell me about dogs",
        }, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert "clarity_score" in data
    assert "suggestions" in data


@pytest.mark.asyncio
async def test_prompt_evaluator_openapi_exposed():
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{BASE}/services/prompt-evaluator/openapi.json")
    assert r.status_code == 200
    spec = r.json()
    assert "paths" in spec
```

- [ ] **Step 2: Test locally**

```bash
# Start services
docker compose up -d --build

# Wait for services to be ready (health checks)
sleep 10

# Run integration tests
RUN_INTEGRATION=1 pytest tests/test_integration.py -v

# Tear down
docker compose down
```

- [ ] **Step 3: Commit**

```bash
git add tests/
git commit -m "feat: integration tests for end-to-end docker compose verification"
```

---

## Summary

| Task | What It Builds | Key Output |
|------|---------------|------------|
| 1 | Project scaffolding + shared lib | config.py, db.py, models.py |
| 2 | Database setup | Alembic migrations, init.sql |
| 3 | Prompt Evaluator API | FastAPI service on :8001 |
| 4 | Prompt Helper API | FastAPI service on :8002 |
| 5 | MCP Gateway | Auto-discovers APIs via OpenAPI, exposes as MCP tools |
| 6 | Infrastructure | docker-compose, Caddy, K8s, Azure DevOps CI/CD |
| 7 | Integration test | End-to-end verification |

**Future tasks (not in this plan):**
- RAG Pipeline API (TAASA) — hybrid search, PDF ingestion, pgvector, Databricks cold storage
- Azure SQL migration
- Azure Cosmos DB integration
- Additional API services
