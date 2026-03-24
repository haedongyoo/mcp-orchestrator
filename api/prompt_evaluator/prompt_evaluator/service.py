import re
import json
from textwrap import dedent
from statistics import mean
from concurrent.futures import ThreadPoolExecutor, as_completed
from anthropic import Anthropic

client = Anthropic()
MODEL = "claude-haiku-4-5"


class PromptEvaluatorService:
    def __init__(self, max_concurrent: int = 3, model: str = MODEL):
        self.max_concurrent = max_concurrent
        self.model = model

    def _chat(self, messages: list, system: str | None = None,
              temperature: float = 1.0, stop_sequences: list[str] | None = None) -> str:
        params = {"model": self.model, "max_tokens": 1000, "messages": messages, "temperature": temperature}
        if system:
            params["system"] = system
        if stop_sequences:
            params["stop_sequences"] = stop_sequences
        response = client.messages.create(**params)
        return response.content[0].text

    def _render(self, template: str, variables: dict) -> str:
        result = template
        for key, value in variables.items():
            result = result.replace("{" + key + "}", str(value))
        return result.replace("{{", "{").replace("}}", "}")

    def generate_unique_ideas(self, task_description: str,
                              prompt_inputs_spec: dict[str, str], num_cases: int) -> list[str]:
        prompt_inputs_str = ", ".join(f'"{k}": str # {v}' for k, v in prompt_inputs_spec.items())
        prompt = dedent("""\
            Generate {num_cases} unique, diverse ideas for testing a prompt that accomplishes this task:

            <task_description>{task_description}</task_description>
            <prompt_inputs>{prompt_inputs}</prompt_inputs>

            Output as a JSON array of brief descriptions.
            ```json
            ["idea1", "idea2", ...]
            ```
            Ensure each idea is clearly distinct, relevant, and specific enough to guide a full test case.
            Remember, only generate {num_cases} unique ideas.
        """)
        rendered = self._render(prompt, {
            "task_description": task_description,
            "num_cases": str(num_cases),
            "prompt_inputs": prompt_inputs_str,
        })
        messages = [
            {"role": "user", "content": rendered},
            {"role": "assistant", "content": "```json"},
        ]
        text = self._chat(messages, stop_sequences=["```"],
                          system="You are a test scenario designer.", temperature=1.0)
        return json.loads(text)

    def generate_test_case(self, task_description: str, idea: str,
                           prompt_inputs_spec: dict[str, str]) -> dict:
        allowed_keys = ", ".join(f'"{k}"' for k in prompt_inputs_spec)
        example_inputs = "\n".join(f'"{k}": "EXAMPLE", // {v}' for k, v in prompt_inputs_spec.items())
        prompt = dedent("""\
            Generate a single detailed test case for prompt evaluation based on:
            <task_description>{task_description}</task_description>
            <specific_idea>{idea}</specific_idea>
            <allowed_input_keys>{allowed_keys}</allowed_input_keys>

            Output Format:
            ```json
            {{
                "prompt_inputs": {{ {example_inputs} }},
                "solution_criteria": ["criterion 1", "criterion 2"]
            }}
            ```
            REQUIREMENTS: Only use keys: {allowed_keys}. Keep criteria concise.
        """)
        rendered = self._render(prompt, {
            "task_description": task_description, "idea": idea,
            "allowed_keys": allowed_keys, "example_inputs": example_inputs,
        })
        messages = [
            {"role": "user", "content": rendered},
            {"role": "assistant", "content": "```json"},
        ]
        text = self._chat(messages, stop_sequences=["```"],
                          system="You are a test case creator.", temperature=0.7)
        test_case = json.loads(text)
        test_case["task_description"] = task_description
        test_case["scenario"] = idea
        return test_case

    def generate_dataset(self, task_description: str,
                         prompt_inputs_spec: dict[str, str], num_cases: int) -> list[dict]:
        ideas = self.generate_unique_ideas(task_description, prompt_inputs_spec, num_cases)
        dataset = []
        with ThreadPoolExecutor(max_workers=self.max_concurrent) as executor:
            futures = {
                executor.submit(self.generate_test_case, task_description, idea, prompt_inputs_spec): idea
                for idea in ideas
            }
            for future in as_completed(futures):
                dataset.append(future.result())
        return dataset

    def grade_output(self, test_case: dict, output: str, extra_criteria: str | None) -> dict:
        prompt_inputs_str = "\n".join(f'"{k}": "{v}"' for k, v in test_case["prompt_inputs"].items())
        criteria_str = "\n".join(test_case["solution_criteria"])

        extra_section = ""
        if extra_criteria:
            extra_section = f"""
            Mandatory Requirements - ANY VIOLATION MEANS AUTOMATIC FAILURE (score 3 or lower):
            <extra_criteria>{extra_criteria}</extra_criteria>
            """

        eval_prompt = dedent("""\
            Evaluate this AI-generated solution with EXTREME RIGOR.

            <task_description>{task_description}</task_description>
            <task_inputs>{{ {prompt_inputs} }}</task_inputs>
            <solution>{output}</solution>
            <criteria>{criteria}</criteria>
            {extra_section}

            Scoring: 1-3 fails mandatory, 4-6 meets mandatory but weak, 7-8 good, 9-10 excellent.
            Grade ONLY on listed criteria. Output JSON:
            {{"strengths": string[], "weaknesses": string[], "reasoning": string, "score": number}}
        """)
        rendered = self._render(eval_prompt, {
            "task_description": test_case["task_description"],
            "prompt_inputs": prompt_inputs_str,
            "output": output,
            "criteria": criteria_str,
            "extra_section": extra_section,
        })
        messages = [
            {"role": "user", "content": rendered},
            {"role": "assistant", "content": "```json"},
        ]
        text = self._chat(messages, stop_sequences=["```"], temperature=0.0)
        return json.loads(text)

    def evaluate_prompt(self, prompt_template: str, test_cases: list[dict],
                        extra_criteria: str | None = None) -> list[dict]:
        results = []
        with ThreadPoolExecutor(max_workers=self.max_concurrent) as executor:
            futures = {}
            for tc in test_cases:
                rendered_prompt = self._render(prompt_template, tc["prompt_inputs"])
                run_future = executor.submit(
                    self._chat,
                    [{"role": "user", "content": rendered_prompt}],
                )
                futures[run_future] = tc

            for future in as_completed(futures):
                tc = futures[future]
                output = future.result()
                grade = self.grade_output(tc, output, extra_criteria)
                results.append({
                    "output": output,
                    "test_case": tc,
                    "score": grade["score"],
                    "reasoning": grade["reasoning"],
                })
        return results
