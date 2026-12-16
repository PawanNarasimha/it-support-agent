from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from guardrails import validate_ticket_tool_call


def build_coordinator(get_ticket_status, search_knowledge_base,  mcp_tools=None):

    if mcp_tools is None:
        mcp_tools = []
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
        model="groq/openai/gpt-oss-20b",
        reasoning_effort="low",
        reasoning_format="hidden",
        max_tokens=200,
        stream_options={"include_usage": True},
    ),
    instruction=(
            "You are the IT Support and Executive Assistant Coordinator. "
            "1. Delegate ticket status and resolution requests to TicketSpecialist. "
            "2. Use search_knowledge_base for how-to and troubleshooting questions. "
            "3. Use check_calendar_availability when users ask to find time or check schedules. "
            "4. Use block_calendar_timeslot to schedule meetings or block focus time. ALWAYS confirm the time with the user before calling this. "
            "5. Use cancel_calendar_meeting to delete existing meetings and free up time. "
            "Do not invent information. Be concise."),
        sub_agents=[ticket_agent],
    tools= coordinator_tools,
    )

    return it_agent