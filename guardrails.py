import re

from google.adk.tools import BaseTool, ToolContext
import logging

logger = logging.getLogger("it_support")


def validate_ticket_tool_call(
    tool: BaseTool,
    args: dict,
    tool_context: ToolContext
) -> dict | None:
    
    logger.info(
        "guardrail_invoked tool=%s args=%s",
        tool.name,
        args
    )

    if tool.name != "get_ticket_status":
        return None

    ticket_id = args.get("ticket_id")

    if not isinstance(ticket_id, str) or not re.fullmatch(
        r"INC-\d{4}", ticket_id
    ):
        return {
            "error": "INVALID_TICKET_ID",
            "ticket_id": str(ticket_id)
        }

    return None