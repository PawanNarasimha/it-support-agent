import asyncio
import re
import time
import logging
from pathlib import Path
from google.adk.agents import Agent
from google.adk.models import Gemini
from google.adk.runners import Runner, InMemoryRunner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import ToolContext
from google.genai import types
from google.adk.models.lite_llm import LiteLlm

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
        return {
            "status": "not_found",
            "ticket_id": ticket_id,
            "error_message": "Ticket ID was not found."
        }

    return {
        "status": "success",
        "ticket_id": ticket_id,
        "ticket_status": ticket["status"],
        "resolution": ticket["resolution"]
    }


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

# 1 define the agent(model+instructions)

ticket_agent = Agent(
    name="TicketSpecialist",
    description="Handles IT ticket status and resolution questions.",
    model=LiteLlm(
        model="groq/openai/gpt-oss-20b",
        reasoning_effort="low",
        reasoning_format="hidden",
        max_tokens=200,
        stream_options={"include_usage": True},
    ),
    instruction=(
        "You specialize in IT ticket status requests. "
        "Always use get_ticket_status for ticket lookups. "
        "Do not invent ticket information. "
        "Respond concisely."
    ),
    tools=[get_ticket_status],
)

it_agent = Agent(
    name="IT_support",
    model=LiteLlm(
        model="groq/openai/gpt-oss-20b",
        reasoning_effort="low",
        reasoning_format="hidden",
        max_tokens=200,
        stream_options={"include_usage": True},
    ),
    instruction=(
        "You are the IT Support Coordinator. "
        "Delegate ticket status and resolution requests to TicketSpecialist. "
        "Use search_knowledge_base for how-to and troubleshooting questions. "
        "Do not invent information. Be concise."),
        sub_agents=[ticket_agent],
    tools= [search_knowledge_base]
)

# 2 define the memory (state management)
session_service = InMemorySessionService()

# 3 Define the orchestrator
runner = Runner(app_name="support_app", agent=it_agent, session_service=session_service)

# 4. Helper function to safely register the session configuration into memory asynchronously
async def setup_session(app_name, user_id, session_id):
    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id
    )