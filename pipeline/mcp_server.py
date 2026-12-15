"""Private, read-only resource checks over MCP stdio."""
import json
import logging
import re
from pathlib import Path

import httpx
from mcp.server.fastmcp import FastMCP

from .issues import issue

ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path.home() / ".ai_doc" / "mcp.json"
server = FastMCP("ai-doc", log_level="ERROR")


def available(item):
    if item["type"] == "file":
        path = Path(item["path"])
        return path.is_absolute() and path.is_file()
    if item["type"] != "https":
        return False
    url = httpx.URL(item["url"])
    if url.scheme != "https" or not url.host or url.userinfo:
        return False
    headers = {}
    if "token" in item:
        headers["Authorization"] = "Bearer " + item["token"]
    # Don't download the body or forward credentials to redirects / environment proxies.
    with httpx.Client(trust_env=False, follow_redirects=False, timeout=5) as client:
        with client.stream("GET", url, headers=headers) as response:
            return response.is_success


@server.tool()
def check_resource(alias: str) -> bool:
    """Check one preconfigured resource by public alias. No contents are returned."""
    event = "unavailable"
    try:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", alias):
            return False
        path = CONFIG.resolve(strict=True)
        if path.is_relative_to(ROOT):
            return False
        resources = json.loads(path.read_text(encoding="utf-8-sig"))["resources"]
        if available(resources[alias]):
            return True
    except Exception:
        # A third-party exception can include the URL, headers or configuration.
        event = "check_failed"
    issue("mcp", event)
    return False


if __name__ == "__main__":
    # HTTP client diagnostics can include private URLs.
    logging.disable(logging.CRITICAL)
    server.run(transport="stdio")
