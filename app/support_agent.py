import asyncio
import re
import os
import sys
import time
import logging
from pathlib import Path
from google.adk.agents import Agent
from google.adk.models import Gemini
from google.adk.runners import Runner, InMemoryRunner
from google.adk.sessions import DatabaseSessionService
from google.adk.tools import ToolContext
from google.genai import types
from google.adk.models.lite_llm import LiteLlm
from .workflows.coordinator import build_coordinator
from .workflows.sequential import build_sequential
from .workflows.parallel import build_parallel
from .workflows.generator_reviewer import build_generator_reviewer
from .workflows.mcp_knowledge import build_mcp_knowledge
from .workflows.structured_output import build_structured_output
from .schemas import TicketResult
from pydantic import ValidationError
from google.adk.tools import McpToolset
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from mcp import StdioServerParameters
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

logging.basicConfig(
    level= logging.INFO,
    format= "%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("it_support")
# tool 
def get_ticket_status(ticket_id: str, tool_context: ToolContext) -> dict[str, str]:
    """
    Retrieves the current status of an IT support ticket.
    Always use this tool when a user asks about a specific ticket ID.
    """
    print(f"\n[SYSTEM LOG: Executing local Python function for {ticket_id}]")
    logger.info(
    "tool_started tool=get_ticket_status ticket_id=%s",
    ticket_id
    )
    tool_context.state["last_ticket_id"] = ticket_id

    # Mocking a database or external API call
    mock_db = {
        "INC-1001": {
            "status": "Resolved",
            "resolution": "Reset user password via Active Directory."
        },
        "INC-1002": {
            "status": "In Progress",
            "resolution": "Awaiting hardware replacement."
        }
    }

    ticket = mock_db.get(ticket_id)
    if ticket is None:
        logger.info(
            "ticket_not_found ticket_id=%s",
            ticket_id
        )

        return TicketResult(
            ticket_id=ticket_id,
            status="Not Found",
            resolution=""
        ).model_dump()
    try:

        ticket_result = TicketResult(
        ticket_id=ticket_id,
        status=ticket["status"],
        resolution=ticket.get("resolution", "")
        )


    except ValidationError as exc:
        logger.error(
        "ticket_validation_failed ticket_id=%s errors=%s",
        ticket_id,
        exc.errors(include_input=False)
        )
        return {
        "error": "INVALID_TICKET_DATA",
        "ticket_id": ticket_id
        }
    
    logger.info(
    "ticket_schema_validated ticket_id=%s status=%s",
    ticket_result.ticket_id,
    ticket_result.status
    )
    return ticket_result.model_dump()




def load_knowledge_base() -> list[dict]:
    folder = Path(__file__).resolve().parent / "knowledge_base"
    articles = []
    for file in sorted(folder.glob("*.md")):
        text=file.read_text(encoding= "utf-8")
        title, _, content = text.partition("\n")
        articles.append({
            "id": file.stem,
            "title": title.removeprefix("# ").strip(),
            "content": content.strip()
        })
    return articles


def search_knowledge_base(query: str) -> dict:
    """
    Search the IT knowledge base for how-to instructions
    and troubleshooting guidance.

    Use this tool when the user asks how to do something
    or how to troubleshoot an IT problem.
    """
    logger.info("tool_started tool=search_knowledge_base query=%r", query)
    # Sample IT documentation
    knowledge_base = load_knowledge_base()

    # Convert the user's query into searchable words
    query_words = {
        word
        for word in re.findall(r"[a-z0-9]+", query.lower())
        if len(word) > 2
    }

    results = []

    # Compare the query with each article
    for article in knowledge_base:
        article_text = (
            article["title"] + " " + article["content"]
        ).lower()

        article_words = set(
            re.findall(r"[a-z0-9]+", article_text)
        )

        # Count matching words
        score = len(query_words & article_words)

        if score > 0:
            results.append({
                "id": article["id"],
                "title": article["title"],
                "content": article["content"],
                "score": score,
            })

    # Put the most relevant matches first
    results.sort(
        key=lambda article: article["score"],
        reverse=True,
    )
    logger.info(
    "knowledge_search_completed result_count=%d article_ids=%s",
    len(results[:3]),
    [article["id"] for article in results[:3]]
)

    if not results:
        return {
            "status": "not_found",
            "query": query,
            "message": "No matching knowledge articles were found.",
        }

    return {
        "status": "success",
        "query": query,
        "results": results[:3],
    }

# Define the MCP Toolset for Calendar
calendar_server_path = Path(__file__).resolve().parent / "mcp_servers" / "calendar_server.py"

calendar_mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=[str(calendar_server_path)]
        )
    )
)


# 1 define the agent(model+instructions)
workflows = {
    "coordinator": build_coordinator,
    "sequential": build_sequential,
    "parallel": build_parallel,
    "generator_reviewer": build_generator_reviewer,
    "mcp": build_mcp_knowledge,
    "structured": build_structured_output,
}

workflow_name = os.getenv("SUPPORT_WORKFLOW", "coordinator")

it_agent = workflows[workflow_name](
    get_ticket_status,
    search_knowledge_base,
    mcp_tools=[calendar_mcp_toolset]
)

# 2 define the memory (state management)
session_service = DatabaseSessionService(
    db_url=os.environ["DATABASE_URL"]
)

# 3 Define the orchestrator
runner = Runner(app_name="support_app", agent=it_agent, session_service=session_service)

# 4. Helper function to safely register the session configuration into memory asynchronously
async def setup_session(app_name, user_id, session_id):
    session = await session_service.get_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session_id
        )
    
    if session is None:
        session = await session_service.create_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session_id
        )
    return session