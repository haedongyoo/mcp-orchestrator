FROM python:3.12-slim

WORKDIR /app

COPY api/shared /app/shared
RUN pip install --no-cache-dir /app/shared

COPY api/prompt_helper /app/service
RUN pip install --no-cache-dir --no-deps /app/service && pip install --no-cache-dir fastapi uvicorn[standard] anthropic

EXPOSE 8002
CMD ["uvicorn", "prompt_helper.app:app", "--host", "0.0.0.0", "--port", "8002"]
