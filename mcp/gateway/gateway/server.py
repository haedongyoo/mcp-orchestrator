import os
import asyncio
import logging
from urllib.parse import urlparse

import httpx
from fastmcp import FastMCP
from fastmcp.server.providers.openapi import OpenAPIProvider

logger = logging.getLogger(__name__)

mcp = FastMCP(
    name="MCP Orchestrator Gateway",
    instructions="Auto-discovered tool gateway. All tools are proxied to their respective API services.",
)


def _service_name_from_url(url: str) -> str:
    host = urlparse(url).hostname or "unknown"
    return host.split(".")[0].replace("-", "_")


async def startup():
    service_urls_str = os.environ.get("SERVICE_URLS", "")
    if not service_urls_str:
        logger.warning("SERVICE_URLS not set — no services to discover")
        return

    service_urls = [u.strip() for u in service_urls_str.split(",") if u.strip()]
    logger.info(f"Discovering tools from {len(service_urls)} service(s)...")

    async with httpx.AsyncClient() as client:
        for url in service_urls:
            try:
                resp = await client.get(f"{url}/openapi.json", timeout=10)
                resp.raise_for_status()
                spec = resp.json()
            except Exception as e:
                logger.warning(f"Failed to fetch OpenAPI from {url}: {e}")
                continue

            service_name = _service_name_from_url(url)
            service_client = httpx.AsyncClient(base_url=url, timeout=60)

            provider = OpenAPIProvider(
                openapi_spec=spec,
                client=service_client,
                validate_output=False,
            )
            mcp.add_provider(provider, namespace=service_name)
            logger.info(f"Added provider for {service_name} ({url})")


def main():
    asyncio.run(startup())
    mcp.run(transport="sse", host="0.0.0.0", port=8100)


if __name__ == "__main__":
    main()
