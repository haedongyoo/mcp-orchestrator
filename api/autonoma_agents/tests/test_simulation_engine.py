import pytest


def test_compute_consensus_bullish_majority():
    from autonoma_agents.services.simulation_engine import SimulationEngine

    predictions = [
        {"agent_name": "hawk", "direction": "bullish", "magnitude": 2.0, "confidence": 0.8,
         "signals": [], "reasoning": ""},
        {"agent_name": "bull", "direction": "bullish", "magnitude": 3.0, "confidence": 0.9,
         "signals": [], "reasoning": ""},
        {"agent_name": "contrarian", "direction": "bearish", "magnitude": 1.0, "confidence": 0.5,
         "signals": [], "reasoning": ""},
    ]

    engine = SimulationEngine()
    consensus = engine.compute_consensus(predictions)

    assert consensus["direction"] == "bullish"
    assert consensus["confidence"] > 0.5
    assert isinstance(consensus["magnitude"], float)


def test_detect_disagreement_high_dissent():
    from autonoma_agents.services.simulation_engine import SimulationEngine

    predictions = [
        {"agent_name": "hawk", "direction": "bearish", "magnitude": 2.0, "confidence": 0.8,
         "signals": [], "reasoning": ""},
        {"agent_name": "bull", "direction": "bullish", "magnitude": 3.0, "confidence": 0.9,
         "signals": [], "reasoning": ""},
        {"agent_name": "contrarian", "direction": "bearish", "magnitude": 1.0, "confidence": 0.7,
         "signals": [], "reasoning": ""},
    ]

    engine = SimulationEngine()
    disagreement, majority_dir, dissenters = engine.detect_disagreement(predictions)

    assert disagreement > 0.3
    assert majority_dir == "bearish"
    assert "bull" in dissenters


def test_detect_disagreement_low_dissent():
    from autonoma_agents.services.simulation_engine import SimulationEngine

    predictions = [
        {"agent_name": "hawk", "direction": "bullish", "magnitude": 2.0, "confidence": 0.8,
         "signals": [], "reasoning": ""},
        {"agent_name": "bull", "direction": "bullish", "magnitude": 3.0, "confidence": 0.9,
         "signals": [], "reasoning": ""},
        {"agent_name": "contrarian", "direction": "bullish", "magnitude": 1.0, "confidence": 0.6,
         "signals": [], "reasoning": ""},
    ]

    engine = SimulationEngine()
    disagreement, majority_dir, dissenters = engine.detect_disagreement(predictions)

    assert disagreement <= 0.3
    assert majority_dir == "bullish"
    assert dissenters == []
