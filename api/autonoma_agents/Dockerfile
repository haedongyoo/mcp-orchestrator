FROM python:3.12-slim

WORKDIR /app

COPY api/autonoma_agents /app/service
RUN pip install --no-cache-dir /app/service

EXPOSE 8003
CMD ["uvicorn", "autonoma_agents.app:app", "--host", "0.0.0.0", "--port", "8003"]
