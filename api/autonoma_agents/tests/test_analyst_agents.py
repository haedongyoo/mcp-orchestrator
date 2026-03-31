import json
from unittest.mock import patch, MagicMock
import pytest


def _mock_claude_response(response_dict: dict) -> MagicMock:
    mock_resp = MagicMock()
    mock_resp.content = [MagicMock(text=json.dumps(response_dict))]
    return mock_resp


def test_run_agent_returns_prediction():
    from autonoma_agents.services.analyst_agents import AnalystAgentsService

    agent_output = {
        "direction": "bullish",
        "magnitude": 2.5,
        "confidence": 0.8,
        "signals": ["strong earnings beat"],
        "reasoning": "Revenue exceeded expectations by 15%",
    }

    with patch("autonoma_agents.services.analyst_agents.client") as mock_client:
        mock_client.messages.create.return_value = _mock_claude_response(agent_output)
        svc = AnalystAgentsService()
        result = svc.run_agent("hawk", "Earnings were very strong this quarter.")

    assert result["direction"] == "bullish"
    assert result["confidence"] == 0.8
    assert result["agent_name"] == "hawk"


def test_run_all_agents_returns_three_predictions():
    from autonoma_agents.services.analyst_agents import AnalystAgentsService

    agent_output = {
        "direction": "bearish",
        "magnitude": 1.0,
        "confidence": 0.6,
        "signals": ["rate hike signal"],
        "reasoning": "Fed tone was hawkish",
    }

    with patch("autonoma_agents.services.analyst_agents.client") as mock_client:
        mock_client.messages.create.return_value = _mock_claude_response(agent_output)
        svc = AnalystAgentsService()
        results = svc.run_all_agents("Fed speech content here.")

    assert len(results) == 3
    agent_names = {r["agent_name"] for r in results}
    assert agent_names == {"hawk", "bull", "contrarian"}


def test_debate_round_calls_claude_for_dissenters():
    from autonoma_agents.services.analyst_agents import AnalystAgentsService

    revised_output = {
        "direction": "bearish",
        "magnitude": 0.5,
        "confidence": 0.5,
        "signals": ["reconsidered"],
        "reasoning": "After seeing majority view, still bearish but less confident",
    }

    with patch("autonoma_agents.services.analyst_agents.client") as mock_client:
        mock_client.messages.create.return_value = _mock_claude_response(revised_output)
        svc = AnalystAgentsService()

        predictions = [
            {"agent_name": "hawk", "direction": "bearish", "magnitude": 2.0, "confidence": 0.8,
             "signals": ["rates"], "reasoning": "hawkish"},
            {"agent_name": "bull", "direction": "bullish", "magnitude": 1.0, "confidence": 0.7,
             "signals": ["growth"], "reasoning": "bullish"},
            {"agent_name": "contrarian", "direction": "bullish", "magnitude": 1.5, "confidence": 0.6,
             "signals": ["contrarian"], "reasoning": "contrarian"},
        ]
        majority_dir = "bullish"
        dissenters = ["hawk"]

        revised = svc.debate_round(
            content="Some content",
            predictions=predictions,
            majority_direction=majority_dir,
            dissenters=dissenters,
        )

    assert len(revised) == 1
    assert revised[0]["agent_name"] == "hawk"
