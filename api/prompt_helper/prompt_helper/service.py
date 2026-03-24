import json
from textwrap import dedent
from anthropic import Anthropic

client = Anthropic()
MODEL = "claude-haiku-4-5"


class PromptHelperService:
    def __init__(self, model: str = MODEL):
        self.model = model

    def _chat(self, messages: list, system: str | None = None,
              temperature: float = 0.3, stop_sequences: list[str] | None = None) -> str:
        params = {"model": self.model, "max_tokens": 2000, "messages": messages, "temperature": temperature}
        if system:
            params["system"] = system
        if stop_sequences:
            params["stop_sequences"] = stop_sequences
        response = client.messages.create(**params)
        return response.content[0].text

    def analyze_prompt(self, prompt: str, context: str | None = None) -> dict:
        context_section = f"\n<context>{context}</context>" if context else ""
        analysis_prompt = dedent(f"""\
            Analyze this prompt for clarity, specificity, and overall quality.

            <prompt>{prompt}</prompt>{context_section}

            Score each dimension 1-10. Identify specific issues and actionable suggestions.
            Respond as JSON:
            {{
                "clarity_score": number,
                "specificity_score": number,
                "overall_score": number,
                "issues": ["issue1", ...],
                "suggestions": ["suggestion1", ...]
            }}
        """)
        messages = [
            {"role": "user", "content": analysis_prompt},
            {"role": "assistant", "content": "```json"},
        ]
        text = self._chat(messages, stop_sequences=["```"],
                          system="You are an expert prompt engineer. Be direct and specific.")
        return json.loads(text)

    def suggest_prompts(self, prompt: str, context: str | None = None,
                        num_variants: int = 3) -> dict:
        context_section = f"\n<context>{context}</context>" if context else ""
        suggest_prompt = dedent(f"""\
            Given this prompt, generate {num_variants} improved variants.

            <original_prompt>{prompt}</original_prompt>{context_section}

            Each variant should fix a different weakness or optimize for a different quality.
            Respond as JSON:
            {{
                "suggested_prompts": ["variant1", "variant2", ...],
                "rationale": ["why this is better 1", "why this is better 2", ...]
            }}
        """)
        messages = [
            {"role": "user", "content": suggest_prompt},
            {"role": "assistant", "content": "```json"},
        ]
        text = self._chat(messages, stop_sequences=["```"],
                          system="You are an expert prompt engineer. Generate clearly improved prompt variants.")
        return json.loads(text)
