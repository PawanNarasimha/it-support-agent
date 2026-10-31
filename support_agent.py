import asyncio
import re
import time
import logging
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
    format= "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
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

def search_knowledge_base(query: str) -> dict:
    """
    Search the IT knowledge base for how-to instructions
    and troubleshooting guidance.

    Use this tool when the user asks how to do something
    or how to troubleshoot an IT problem.
    """
    logger.info("tool_started tool=search_knowledge_base query=%r", query)
    # Sample IT documentation
    knowledge_base = [
        {
            "id": "KB-001",
            "title": "Reset a forgotten password",
            "content": (
                "Open the self-service password portal. "
                "Choose Forgot Password and verify your identity "
                "using the registered method. Follow the reset "
                "instructions. If verification fails, contact IT. "
                "Never share your password or verification code."
            ),
        },
        {
            "id": "KB-002",
            "title": "Troubleshoot VPN connection problems",
            "content": (
                "Confirm that your internet connection works. "
                "Disconnect and reconnect to the VPN. Check your "
                "credentials and complete the MFA prompt. If the "
                "connection still fails, note the error and contact IT."
            ),
        },
        {
            "id": "KB-003",
            "title": "Request a laptop replacement",
            "content": (
                "Create an IT ticket describing the device problem. "
                "Include the asset tag, symptoms, and troubleshooting "
                "already attempted. Replacement requires IT approval "
                "and depends on device availability."
            ),
        },
    ]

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
it_agent = Agent(
    name="IT_support",
    model=LiteLlm(
        model="groq/qwen/qwen3.8-27b",
        reasoning_effort="none",
        reasoning_format="hidden",
        max_tokens=400,
        stream_options={"include_usage": True},
    ),
    instruction=(
        "You are a helpful IT support assistant. "
        "Use get_ticket_status for questions about specific ticket IDs. "
        "Use search_knowledge_base for IT how-to and troubleshooting questions. "
        "Base factual answers on the information returned by your tools. "
        "If no relevant information is found, say so. "
        "Answer concisely."
        "The last ticket ID looked up in this conversation is "
        "{last_ticket_id?}. "
        "If the user refers to that ticket or the previous ticket, "
        "use the stored ID to look up its current status."),
    tools= [get_ticket_status, search_knowledge_base]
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

if __name__ == "__main__":
    print("IT Support Agent initialized. Type 'exit' to quit.")
    current_session = "terminal_01"
    current_user = "pawan"
    app_id = "support_app"


    asyncio.run(setup_session(app_id, current_user, current_session))
    
    while True:
        prompt = input("\nUser: ").strip()
        if not prompt:
            continue
        if prompt.lower() == 'exit':
            break

        # Wrapped raw string input into a schema that provides the '.role' attribute
        formatted_message = types.Content(
            role="user",
            parts=[types.Part.from_text(text=prompt)]
        )
        request_started_at = time.perf_counter()
        tool_call_count = 0
        tool_result_count = 0
        model_call_count = 0
        input_token_count = 0
        output_token_count = 0
        # Strict keyword arguments
        response_stream = runner.run(
            new_message=formatted_message,  # Pass the structured data type
            user_id=current_user, 
            session_id=current_session
        )
        
        print("Agent: ", end="", flush=True)
        
        for event in response_stream:
            # Capture model token usage
            usage = getattr(event, "usage_metadata", None)

            if usage is not None:

                model_call_count += 1

                input_tokens = usage.prompt_token_count or 0
                output_tokens = usage.candidates_token_count or 0
                model_total_tokens = usage.total_token_count or (
                    input_tokens + output_tokens
                )

                input_token_count += input_tokens
                output_token_count += output_tokens

                logger.info(
                    "model_usage input_tokens=%d "
                    "output_tokens=%d total_tokens=%d",
                    input_tokens,
                    output_tokens,
                    model_total_tokens
                )
            total_tokens = input_token_count + output_token_count
            function_calls = event.get_function_calls()
            tool_call_count += len(function_calls)

            # 1. Detect tools requested by the LLM
            for call in function_calls:
                logger.info(
                    "tool_call_requested tool=%s args = %r",
                    call.name,
                    call.args
                )

            # 2. Detect results returned by Python tools
            function_responses = event.get_function_responses()
            tool_result_count += len(function_responses)
            for response in function_responses:
                logger.info(
                    "tool_result_received tool=%s",
                    response.name
                )

            # 3. Detect errors
            error_code = getattr(event, "error_code", None)
            error_message = getattr(event, "error_message", None)

            if error_code or error_message:
                logger.error(
                    "agent_event_error code=%s message=%s",
                    error_code,
                    error_message
                )

            # 4. Display agent text
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        print(part.text, end="", flush=True)

            # 5. Detect completion
            if event.is_final_response():
                logger.info("agent_response_completed")

            request_duration = time.perf_counter() - request_started_at
        logger.info(
            
            "request_metrics duration_seconds=%.3f "
            "model_calls=%d "
            "tool_calls=%d "
            "tool_results=%d "
            "input_tokens=%d "
            "output_tokens=%d "
            "total_tokens=%d",
            request_duration,
            model_call_count,
            tool_call_count,
            tool_result_count,
            input_token_count,
            output_token_count,
            total_tokens 
            )

        print()