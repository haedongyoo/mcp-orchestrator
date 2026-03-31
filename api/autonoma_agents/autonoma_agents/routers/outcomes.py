from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from autonoma_agents.db import get_conn
from autonoma_agents.schemas import (
    ResolveRequest, PredictionRecord, AccuracyResponse,
)

router = APIRouter(prefix="/outcomes", tags=["outcomes"])


def _check_prediction_correct(predicted_direction: str, actual_pct_change: float) -> bool:
    if predicted_direction == "up":
        return actual_pct_change > 0
    elif predicted_direction == "down":
        return actual_pct_change < 0
    else:  # neutral
        return abs(actual_pct_change) < 1.0


@router.post("/predictions/{pred_id}/resolve", response_model=PredictionRecord, operation_id="resolve_prediction")
def resolve_prediction(pred_id: str, req: ResolveRequest):
    conn = get_conn()
    row = conn.execute(
        "SELECT predicted_direction FROM predictions WHERE id = ?", [pred_id]
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Prediction not found")

    predicted_direction = row[0]
    correct = _check_prediction_correct(predicted_direction, req.actual_pct_change)
    now = datetime.now(timezone.utc)

    conn.execute(
        """UPDATE predictions
           SET actual_pct_change = ?, outcome_resolved = true,
               prediction_correct = ?, resolved_at = ?
           WHERE id = ?""",
        [req.actual_pct_change, correct, now, pred_id],
    )

    return _fetch_prediction(pred_id)


@router.get("/predictions", response_model=list[PredictionRecord], operation_id="list_predictions")
def list_predictions():
    conn = get_conn()
    rows = conn.execute(
        """SELECT id, simulation_id, ticker, predicted_direction, predicted_confidence,
                  horizon_days, actual_pct_change, outcome_resolved, prediction_correct,
                  created_at, resolved_at
           FROM predictions ORDER BY created_at DESC"""
    ).fetchall()
    return [_row_to_prediction(r) for r in rows]


@router.get("/accuracy", response_model=AccuracyResponse, operation_id="accuracy")
def accuracy():
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]
    resolved = conn.execute("SELECT COUNT(*) FROM predictions WHERE outcome_resolved = true").fetchone()[0]
    correct = conn.execute("SELECT COUNT(*) FROM predictions WHERE prediction_correct = true").fetchone()[0]
    incorrect = resolved - correct
    pending = total - resolved

    accuracy_pct = round((correct / resolved) * 100, 1) if resolved > 0 else None

    return AccuracyResponse(
        total_predictions=total,
        resolved=resolved,
        pending=pending,
        correct=correct,
        incorrect=incorrect,
        accuracy_pct=accuracy_pct,
    )


def _fetch_prediction(pred_id: str) -> PredictionRecord:
    conn = get_conn()
    row = conn.execute(
        """SELECT id, simulation_id, ticker, predicted_direction, predicted_confidence,
                  horizon_days, actual_pct_change, outcome_resolved, prediction_correct,
                  created_at, resolved_at
           FROM predictions WHERE id = ?""",
        [pred_id],
    ).fetchone()
    return _row_to_prediction(row)


def _row_to_prediction(r) -> PredictionRecord:
    return PredictionRecord(
        id=r[0], simulation_id=r[1], ticker=r[2], predicted_direction=r[3],
        predicted_confidence=r[4], horizon_days=r[5], actual_pct_change=r[6],
        outcome_resolved=r[7], prediction_correct=r[8],
        created_at=r[9].isoformat() if r[9] else "",
        resolved_at=r[10].isoformat() if r[10] else None,
    )
