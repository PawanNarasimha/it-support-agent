from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from app.schemas import TicketResult


def build_structured_output(_ticket_tool, _knowledge_tool):

    return Agent(
        name="TicketFormatter",
        model=LiteLlm(
            model="groq/openai/gpt-oss-20b",
            reasoning_effort="low",
            reasoning_format="hidden",
            max_tokens=300,
            stream_options={"include_usage": True},
        ),
        instruction=(
            "Extract ticket information from the user's message. "
            "Return the information according to the required schema. "
            "Use only facts explicitly provided by the user. "
            "Do not invent ticket information."
        ),
        output_schema=TicketResult,
    )