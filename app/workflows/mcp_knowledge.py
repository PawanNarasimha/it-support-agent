
import sys
from pathlib import Path

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import (
    StdioConnectionParams,
)
from mcp import StdioServerParameters


def build_mcp_knowledge(_ticket_tool, _knowledge_tool):

    server_file = (
        Path(__file__).resolve().parents[1]
        / "mcp_servers"
        / "knowledge_server.py"
    )

    mcp_tools = McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=sys.executable,
                args=[str(server_file)],
            ),
            timeout=10,
        ),
        tool_filter=["get_knowledge_article"],
    )

    return Agent(
        name="MCPKnowledgeAssistant",
        model=LiteLlm(
            model="groq/openai/gpt-oss-20b",
            reasoning_effort="low",
            reasoning_format="hidden",
            max_tokens=300,
            stream_options={"include_usage": True},
        ),
        instruction=(
            "You help users read IT knowledge articles. "
            "When given a KB article ID, use get_knowledge_article. "
            "Summarize only information returned by the tool."
        ),
        tools=[mcp_tools],
    )
