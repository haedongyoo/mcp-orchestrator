from pydantic import BaseModel


class PromptInputSpec(BaseModel):
    variables: dict[str, str]


class GenerateDatasetRequest(BaseModel):
    task_description: str
    prompt_inputs_spec: PromptInputSpec
    num_cases: int = 3


class TestCase(BaseModel):
    prompt_inputs: dict[str, str]
    solution_criteria: list[str]
    task_description: str
    scenario: str


class GenerateDatasetResponse(BaseModel):
    dataset_id: str
    test_cases: list[TestCase]


class EvaluateRequest(BaseModel):
    prompt_template: str
    dataset_id: str | None = None
    test_cases: list[TestCase] | None = None
    extra_criteria: str | None = None


class EvaluationResult(BaseModel):
    output: str
    test_case: TestCase
    score: float
    reasoning: str


class EvaluateResponse(BaseModel):
    evaluation_id: str
    results: list[EvaluationResult]
    average_score: float
