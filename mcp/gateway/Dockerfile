FROM python:3.12-slim

WORKDIR /app

COPY api/shared /app/shared
RUN pip install --no-cache-dir /app/shared

COPY mcp/gateway /app/gateway-pkg
RUN pip install --no-cache-dir --no-deps /app/gateway-pkg && pip install --no-cache-dir fastmcp httpx

EXPOSE 8100
ENV SERVICE_URLS=""
CMD ["python", "-m", "gateway.server"]
