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
