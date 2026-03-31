from __future__ import annotations

import os
import duckdb

DB_PATH = os.environ.get("AUTONOMA_DB_PATH", "data/autonoma.duckdb")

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


def init_tables() -> None:
    conn = get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS investment_content (
            id VARCHAR PRIMARY KEY,
            content_text VARCHAR NOT NULL,
            content_type VARCHAR NOT NULL,
            ticker VARCHAR,
            speaker VARCHAR,
            source_url VARCHAR,
            metadata JSON,
            created_at TIMESTAMP DEFAULT current_timestamp
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS simulations (
            id VARCHAR PRIMARY KEY,
            content_id VARCHAR NOT NULL,
            consensus_direction VARCHAR NOT NULL,
            consensus_magnitude FLOAT NOT NULL,
            consensus_confidence FLOAT NOT NULL,
            agent_predictions JSON NOT NULL,
            debate_summary VARCHAR,
            debate_rounds_used INTEGER DEFAULT 0,
            dissent JSON,
            created_at TIMESTAMP DEFAULT current_timestamp
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            id VARCHAR PRIMARY KEY,
            simulation_id VARCHAR NOT NULL,
            ticker VARCHAR NOT NULL,
            predicted_direction VARCHAR NOT NULL,
            predicted_confidence FLOAT NOT NULL,
            horizon_days INTEGER NOT NULL,
            actual_pct_change DOUBLE,
            outcome_resolved BOOLEAN DEFAULT false,
            prediction_correct BOOLEAN,
            created_at TIMESTAMP DEFAULT current_timestamp,
            resolved_at TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS agent_config (
            id VARCHAR PRIMARY KEY,
            config_key VARCHAR NOT NULL,
            config_value JSON NOT NULL,
            updated_at TIMESTAMP DEFAULT current_timestamp
        )
    """)
