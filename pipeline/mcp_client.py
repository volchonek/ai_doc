import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check_resources(aliases):
    options = StdioServerParameters(
        command=sys.executable, args=["-m", "pipeline.mcp_server"],
        cwd=Path(__file__).resolve().parents[1],
    )
    async with asyncio.timeout(45), stdio_client(options) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            for alias in aliases:
                result = await session.call_tool("check_resource", {"alias": alias})
                if result.isError or result.structuredContent != {"result": True}:
                    return False
    return True
