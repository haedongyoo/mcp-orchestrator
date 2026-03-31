import os
import tempfile
import duckdb
import pytest


def test_init_tables_creates_all_four_tables(tmp_path):
    db_path = str(tmp_path / "test.duckdb")
    os.environ["AUTONOMA_DB_PATH"] = db_path

    # Force reimport to pick up new env var
    import importlib
    import autonoma_agents.db as db_mod
    importlib.reload(db_mod)

    db_mod.init_tables()
    db_mod.close_conn()

    conn = duckdb.connect(db_path, read_only=True)
    tables = [row[0] for row in conn.execute("SHOW TABLES").fetchall()]
    conn.close()

    assert "investment_content" in tables
    assert "simulations" in tables
    assert "predictions" in tables
    assert "agent_config" in tables


def test_get_conn_returns_duckdb_connection(tmp_path):
    db_path = str(tmp_path / "test.duckdb")
    os.environ["AUTONOMA_DB_PATH"] = db_path

    import importlib
    import autonoma_agents.db as db_mod
    importlib.reload(db_mod)

    conn = db_mod.get_conn()
    assert conn is not None
    # Verify it's usable
    result = conn.execute("SELECT 1").fetchone()
    assert result == (1,)
