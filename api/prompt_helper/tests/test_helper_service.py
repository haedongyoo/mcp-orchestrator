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
