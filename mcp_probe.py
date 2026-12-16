import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters


async def main():
    server_path = (
        Path(__file__).resolve().parent
        / "mcp_servers"
        / "calendar_server.py"
    )

    server = StdioServerParameters(
        command=sys.executable,
        args=[str(server_path)],
    )

    async with Client(server) as client:
        print("1. MCP connection established")
        
        tools = await client.list_tools()
        for tool in tools.tools:
            print(f" - Tool: {tool.name} | {tool.description}")

        print("\n2. Testing: check_calendar_availability")
        result = await client.call_tool(
            "check_calendar_availability",
            {"date": "2026-12-15", "duration_minutes": 60}
        )
        for block in result.content:
            if hasattr(block, "text"):
                print("Result:", block.text)

        print("\n3. Testing: block_calendar_timeslot")
        result2 = await client.call_tool(
            "block_calendar_timeslot",
            {"title": "Deep Work", "start_time": "2026-12-15T11:00:00", "end_time": "2026-12-15T12:00:00"}
        )
        for block in result2.content:
            if hasattr(block, "text"):
                print("Result:", block.text)


asyncio.run(main())