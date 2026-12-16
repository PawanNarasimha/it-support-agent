from google.adk.agents import Agent, ParallelAgent, SequentialAgent
from google.adk.models.lite_llm import LiteLlm


def build_parallel(get_ticket_status, search_knowledge_base):

    model = LiteLlm(
        model="groq/openai/gpt-oss-20b",
        reasoning_effort="low",
        reasoning_format="hidden",
        max_tokens=220,
        stream_options={"include_usage": True},
    )

    ticket_agent = Agent(
        name="TicketInvestigator",
        model=model,
        instruction=(
            "Investigate the ticket mentioned in the user's request. "
            "Use get_ticket_status. "
            "Report the ticket ID, status and resolution briefly. "
            "If no ticket ID is provided, say so."
        ),
        tools=[get_ticket_status],
        output_key="ticket_findings",
    )

    knowledge_agent = Agent(
        name="KnowledgeInvestigator",
        model=model,
        instruction=(
            "Find troubleshooting guidance relevant to the user's request. "
            "Use search_knowledge_base. "
            "Summarize relevant steps in 2 short sentences. "
            "Do not invent information."
        ),
        tools=[search_knowledge_base],
        output_key="knowledge_findings",
    )

    parallel_research = ParallelAgent(
        name="ParallelInvestigation",
        sub_agents=[ticket_agent, knowledge_agent],
    )

    synthesizer = Agent(
        name="ResponseSynthesizer",
        model=model,
        instruction=(
            "Combine these two investigation results into one concise answer. "
            "Do not invent information.\n"
            "Ticket: {ticket_findings}\n"
            "Knowledge: {knowledge_findings}"
        ),
    )

    return SequentialAgent(
        name="ParallelSupportWorkflow",
        sub_agents=[parallel_research, synthesizer],
    )