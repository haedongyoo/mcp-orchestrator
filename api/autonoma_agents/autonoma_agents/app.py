from __future__ import annotations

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
