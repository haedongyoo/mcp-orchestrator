from __future__ import annotations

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


@router.post("/simulate", response_model=SimulationResponse, operation_id="simulate")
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

    # Fetch created_at
    created_row = conn.execute(
        "SELECT created_at FROM simulations WHERE id = ?", [sim_id]
    ).fetchone()

    return SimulationResponse(
        id=sim_id,
        content_id=req.content_id,
        consensus_direction=consensus["direction"],
        consensus_magnitude=consensus["magnitude"],
        consensus_confidence=consensus["confidence"],
        agent_predictions=[AgentPrediction(**p) for p in predictions],
        debate_summary=debate_summary,
        debate_rounds_used=debate_rounds,
        created_at=created_row[0].isoformat() if created_row else "",
    )


@router.get("/simulations", response_model=list[SimulationListItem], operation_id="list_simulations")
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


@router.get("/simulations/{sim_id}", response_model=SimulationResponse, operation_id="get_simulation")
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
