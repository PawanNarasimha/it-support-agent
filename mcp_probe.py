import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters


async def main():
    server_path = (
        Path(__file__).resolve().parent
        / "mcp_servers"
        / "knowledge_server.py"
    )

    server = StdioServerParameters(
        command=sys.executable,
        args=[str(server_path)],
    )

    async with Client(server) as client:
        print("2. MCP connection established")
        print("Protocol version:", client.protocol_version)

        # 1. Discover tools
        tools = await client.list_tools()

        for tool in tools.tools:
            print("Tool name:", tool.name)
            print("Description:", tool.description)
            print("Input schema:", tool.input_schema)

        # 2. Execute one tool
        result = await client.call_tool(
            "get_knowledge_article",
            {"article_id": "KB-001"},
        )
        print("3. MCP connection closed")

        print("Tool error:", result.is_error)

        for block in result.content:
            if hasattr(block, "text"):
                print("Tool result:", block.text)


asyncio.run(main())