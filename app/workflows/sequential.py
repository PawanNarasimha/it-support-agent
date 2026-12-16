from google.adk.agents import Agent, SequentialAgent
from google.adk.models.lite_llm import LiteLlm


def build_sequential(get_ticket_status, search_knowledge_base):

    model = LiteLlm(
        model="groq/openai/gpt-oss-20b",
        reasoning_effort="low",
        reasoning_format="hidden",
        max_tokens=300,
        stream_options={"include_usage": True},
    )

    intake_agent = Agent(
        name="IssueIntake",
        model=model,
        instruction=(
            "Summarize the user's latest IT support request "
            "in one short sentence. Preserve ticket IDs. "
            "Output only the summary."
        ),
        output_key="issue_summary",
    )

    resolver_agent = Agent(
        name="IssueResolver",
        model=model,
        instruction=(
            "Resolve the IT support request: {issue_summary}. "
            "For ticket status use get_ticket_status. "
            "For troubleshooting use search_knowledge_base. "
            "Use tool results and never invent facts. "
            "Respond concisely."
        ),
        tools=[get_ticket_status, search_knowledge_base],
    )

    return SequentialAgent(
        name="SequentialSupport",
        sub_agents=[intake_agent, resolver_agent],
    )