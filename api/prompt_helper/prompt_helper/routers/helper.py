from fastapi import APIRouter
from prompt_helper.schemas import (
    AnalyzeRequest, AnalyzeResponse,
    SuggestRequest, SuggestResponse,
)
from prompt_helper.service import PromptHelperService

router = APIRouter(prefix="/helper", tags=["helper"])
service = PromptHelperService()


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_prompt(req: AnalyzeRequest):
    result = service.analyze_prompt(prompt=req.prompt, context=req.context)
    return AnalyzeResponse(**result)


@router.post("/suggest", response_model=SuggestResponse)
def suggest_prompts(req: SuggestRequest):
    result = service.suggest_prompts(
        prompt=req.prompt, context=req.context, num_variants=req.num_variants,
    )
    return SuggestResponse(original_prompt=req.prompt, **result)
