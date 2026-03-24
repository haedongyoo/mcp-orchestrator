import uuid
from fastapi import APIRouter
from prompt_evaluator.schemas import (
    GenerateDatasetRequest, GenerateDatasetResponse,
    EvaluateRequest, EvaluateResponse, EvaluationResult, TestCase,
)
from prompt_evaluator.service import PromptEvaluatorService

router = APIRouter(prefix="/evaluate", tags=["evaluator"])
service = PromptEvaluatorService()


@router.post("/generate-dataset", response_model=GenerateDatasetResponse)
def generate_dataset(req: GenerateDatasetRequest):
    test_cases = service.generate_dataset(
        task_description=req.task_description,
        prompt_inputs_spec=req.prompt_inputs_spec.variables,
        num_cases=req.num_cases,
    )
    return GenerateDatasetResponse(
        dataset_id=str(uuid.uuid4()),
        test_cases=[TestCase(**tc) for tc in test_cases],
    )


@router.post("/run", response_model=EvaluateResponse)
def run_evaluation(req: EvaluateRequest):
    test_cases = [tc.model_dump() for tc in req.test_cases] if req.test_cases else []
    results = service.evaluate_prompt(
        prompt_template=req.prompt_template,
        test_cases=test_cases,
        extra_criteria=req.extra_criteria,
    )
    avg = sum(r["score"] for r in results) / len(results) if results else 0
    return EvaluateResponse(
        evaluation_id=str(uuid.uuid4()),
        results=[EvaluationResult(**r) for r in results],
        average_score=avg,
    )
