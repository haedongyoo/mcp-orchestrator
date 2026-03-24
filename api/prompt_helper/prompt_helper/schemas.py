from pydantic import BaseModel


class AnalyzeRequest(BaseModel):
    prompt: str
    context: str | None = None


class AnalyzeResponse(BaseModel):
    clarity_score: float
    specificity_score: float
    overall_score: float
    issues: list[str]
    suggestions: list[str]


class SuggestRequest(BaseModel):
    prompt: str
    context: str | None = None
    num_variants: int = 3


class SuggestResponse(BaseModel):
    original_prompt: str
    suggested_prompts: list[str]
    rationale: list[str]
