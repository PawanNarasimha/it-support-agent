from google.adk.agents import Agent, SequentialAgent
from google.adk.models.lite_llm import LiteLlm


def build_generator_reviewer(
    get_ticket_status,
    search_knowledge_base
):

    model = LiteLlm(
        model="groq/openai/gpt-oss-20b",
        reasoning_effort="low",
        reasoning_format="hidden",
        max_tokens=220,
        stream_options={"include_usage": True},
    )

    generator = Agent(
        name="ResolutionGenerator",
        model=model,
        instruction=(
            "You are an IT support resolution writer. "
            "Use get_ticket_status for ticket requests and "
            "search_knowledge_base for troubleshooting. "
            "Draft a concise helpful answer based on tool results. "
            "Do not invent facts."
        ),
        tools=[get_ticket_status, search_knowledge_base],
        output_key="draft_response",
    )

    reviewer = Agent(
        name="ResolutionReviewer",
        model=model,
        instruction=(
            "You are an independent IT support reviewer. "
            "Review this draft response:\n"
            "{draft_response}\n\n"
            "Verify factual claims using the available tools. "
            "For a ticket ID, call get_ticket_status to verify its status. "
            "Use search_knowledge_base when verifying troubleshooting advice. "
            "Do not treat the draft itself as evidence. "
            "Remove unsupported promises, policies, timelines, "
            "or automatic closure claims. "
            "Return only the corrected final response, "
            "not your review notes. Keep it concise."
        ),
        tools=[get_ticket_status, search_knowledge_base],
    )

    return SequentialAgent(
        name="GeneratorReviewerWorkflow",
        sub_agents=[generator, reviewer],
    )