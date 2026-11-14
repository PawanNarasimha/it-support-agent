from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from guardrails import validate_ticket_tool_call


def build_coordinator(get_ticket_status, search_knowledge_base):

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
    tools= [search_knowledge_base],
    )

    return it_agent