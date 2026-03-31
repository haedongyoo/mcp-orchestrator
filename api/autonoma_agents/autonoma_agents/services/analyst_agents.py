import re
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from anthropic import Anthropic


def _parse_json(text: str) -> dict:
    """Parse JSON from LLM response, stripping markdown fences if present."""
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", text.strip())
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    return json.loads(cleaned)

client = Anthropic()
MODEL = "claude-haiku-4-5"

AGENT_PERSONAS = {
    "hawk": {
        "name": "hawk",
        "bias": "Hawkish — focused on rates, inflation, and monetary tightening",
        "focus": "Interest rate signals, inflation data, central bank policy, credit conditions",
    },
    "bull": {
        "name": "bull",
        "bias": "Growth optimist — focused on earnings momentum and sector tailwinds",
        "focus": "Revenue growth, margin expansion, sector trends, positive guidance",
    },
    "contrarian": {
        "name": "contrarian",
        "bias": "Challenges consensus — looks for crowded positioning and surprises",
        "focus": "Crowded trades, overlooked risks, sentiment extremes, second-order effects",
    },
}

ANALYSIS_SYSTEM = """You are a financial analyst agent with the following persona:
Name: {name}
Bias: {bias}
Focus areas: {focus}

Analyze the provided content and return your prediction as JSON:
{{
    "direction": "bullish" | "bearish" | "neutral",
    "magnitude": <expected percentage move as float>,
    "confidence": <0.0 to 1.0>,
    "signals": [<list of key signals you identified>],
    "reasoning": "<your analysis reasoning>"
}}

Return ONLY valid JSON, no markdown fencing."""

DEBATE_SYSTEM = """You are the {name} analyst. The majority view is {majority_direction}.
Their reasoning: {majority_reasoning}

You dissented. Reconsider given the majority argument, but hold your ground if warranted.
Return your revised prediction as JSON:
{{
    "direction": "bullish" | "bearish" | "neutral",
    "magnitude": <expected percentage move as float>,
    "confidence": <0.0 to 1.0>,
    "signals": [<list of key signals>],
    "reasoning": "<revised reasoning>"
}}

Return ONLY valid JSON, no markdown fencing."""


class AnalystAgentsService:
    def __init__(self, model: str = MODEL, max_concurrent: int = 3):
        self.model = model
        self.max_concurrent = max_concurrent

    def _chat(self, system: str, user_content: str) -> str:
        response = client.messages.create(
            model=self.model,
            max_tokens=1000,
            temperature=0.7,
            system=system,
            messages=[{"role": "user", "content": user_content}],
        )
        return response.content[0].text

    def run_agent(self, agent_name: str, content: str) -> dict:
        persona = AGENT_PERSONAS[agent_name]
        system = ANALYSIS_SYSTEM.format(**persona)
        raw = self._chat(system, content)
        prediction = _parse_json(raw)
        prediction["agent_name"] = agent_name
        return prediction

    def run_all_agents(self, content: str) -> list[dict]:
        results = []
        with ThreadPoolExecutor(max_workers=self.max_concurrent) as executor:
            futures = {
                executor.submit(self.run_agent, name, content): name
                for name in AGENT_PERSONAS
            }
            for future in as_completed(futures):
                results.append(future.result())
        return results

    def debate_round(
        self,
        content: str,
        predictions: list[dict],
        majority_direction: str,
        dissenters: list[str],
    ) -> list[dict]:
        majority_preds = [p for p in predictions if p["agent_name"] not in dissenters]
        majority_reasoning = "; ".join(p["reasoning"] for p in majority_preds)

        revised = []
        with ThreadPoolExecutor(max_workers=self.max_concurrent) as executor:
            futures = {}
            for dissenter_name in dissenters:
                persona = AGENT_PERSONAS[dissenter_name]
                system = DEBATE_SYSTEM.format(
                    name=persona["name"],
                    majority_direction=majority_direction,
                    majority_reasoning=majority_reasoning,
                )
                futures[executor.submit(self._chat, system, content)] = dissenter_name

            for future in as_completed(futures):
                name = futures[future]
                raw = future.result()
                pred = _parse_json(raw)
                pred["agent_name"] = name
                revised.append(pred)

        return revised
