from fastapi import FastAPI
from prompt_evaluator.routers.evaluator import router as evaluator_router

app = FastAPI(
    title="Prompt Evaluator API",
    description="Generates test datasets and evaluates prompt quality",
    version="0.1.0",
)

app.include_router(evaluator_router)


@app.get("/health")
def health():
    return {"status": "healthy", "service": "prompt-evaluator"}
