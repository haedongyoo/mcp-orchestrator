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
