import os
from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from app.guardrails import validate_ticket_tool_call
LiteLlm.suppress_debug_info = True

from dotenv import load_dotenv
load_dotenv()


def build_coordinator(get_ticket_status, search_knowledge_base,  mcp_tools=None):

    if mcp_tools is None:
        mcp_tools = []
    ticket_agent = Agent(
    name="TicketSpecialist",
    description="Handles IT ticket status and resolution questions.",
    model=LiteLlm(
        model= os.getenv("model"),
        max_tokens=200,
        stream_options={"include_usage": True},
    ),
    instruction=(
        "You specialize in IT ticket status requests. "
        "Always use get_ticket_status for ticket lookups. "
        "Do not invent ticket information. "
        "Respond concisely. "
        "Previously checked ticket: {last_ticket_id?}. "
        "When the user says 'that ticket', use this ID if available. "
        "Call get_ticket_status to retrieve its current status."
    ),
    tools=[get_ticket_status],     
    before_tool_callback=validate_ticket_tool_call, )

    # Combine local tools with any MCP toolsets passed in
    coordinator_tools = [search_knowledge_base] + mcp_tools

    it_agent = Agent(
    name="IT_support",
    model=LiteLlm(
        model= os.getenv("model"),
        max_tokens=1000,
        stream_options={"include_usage": True},
        extra_body={"reasoning": {"exclude": True}},
    ),
    instruction=(
        "You are the IT Support and Executive Assistant Coordinator. "
        "CRITICAL OPERATIONAL RULES:\n"
        "1. NO HALLUCINATION OF CRITICAL PARAMETERS: You must NEVER guess, assume, or invent specific factual values required by tools. Critical parameters include: dates, times, ticket IDs, names, locations, and financial amounts.\n"
        "2. THE CLARIFICATION LOOP: If a tool's schema requires a critical parameter and the user has not explicitly provided it, you MUST stop and ask the user for that exact information. Do NOT make up a plausible value just to satisfy the tool schema.\n"
        "3. Delegate ticket status requests to TicketSpecialist.\n"
        "4. Use search_knowledge_base for how-to and troubleshooting questions.\n"
        "5. Be concise. Rely strictly on tool outputs for facts; do not add unsupported claims."
        "6. NO INTERNAL MONOLOGUE: Do not output your internal reasoning, thought process, or step-by-step analysis. Only output the final, direct response to the user."
    ),
    sub_agents=[ticket_agent],
    tools= coordinator_tools,
    )

    return it_agent