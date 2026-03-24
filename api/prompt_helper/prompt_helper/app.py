from fastapi import FastAPI
from prompt_helper.routers.helper import router as helper_router

app = FastAPI(
    title="Prompt Helper API",
    description="Analyzes prompts and suggests improvements",
    version="0.1.0",
)

app.include_router(helper_router)


@app.get("/health")
def health():
    return {"status": "healthy", "service": "prompt-helper"}
