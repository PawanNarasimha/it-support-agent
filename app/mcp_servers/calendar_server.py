# mcp_servers/calendar_server.py
import sys
import logging
from mcp.server.mcpserver import MCPServer

# Log to stderr so it doesn't corrupt the stdio JSON-RPC stream
logging.basicConfig(level=logging.INFO, format="%(asctime)s [MCP-CAL] %(message)s", stream=sys.stderr)
logger = logging.getLogger("mcp_calendar")

# Initialize the v2 MCPServer
mcp = MCPServer("google-calendar-mcp")

MOCK_EVENTS = {
    "evt_001": {"title": "Weekly Sync", "start": "2026-12-15T10:00:00", "end": "2026-12-15T11:00:00"},
    "evt_002": {"title": "Client Call", "start": "2026-12-15T14:00:00", "end": "2026-12-15T15:00:00"},
}

@mcp.tool()
def check_calendar_availability(date: str, duration_minutes: int) -> str:
    """Check if the user's calendar is free for a given duration on a specific date."""
    logger.info(f"Checking availability for {date}, {duration_minutes} minutes")
    return f"Available slots on {date} for {duration_minutes} mins: 09:00-10:00, 11:00-14:00"

@mcp.tool()
def block_calendar_timeslot(title: str, start_time: str, end_time: str) -> str:
    """Block a specific timeslot on the user's calendar."""
    logger.info(f"Blocking timeslot: {title} from {start_time} to {end_time}")
    event_id = f"evt_{len(MOCK_EVENTS) + 1:03d}"
    MOCK_EVENTS[event_id] = {"title": title, "start": start_time, "end": end_time}
    return f"SUCCESS: Blocked '{title}' from {start_time} to {end_time}. Event ID: {event_id}"

@mcp.tool()
def cancel_calendar_meeting(event_id: str) -> str:
    """Delete an existing meeting from the calendar to free up time."""
    logger.info(f"Cancelling meeting: {event_id}")
    if event_id in MOCK_EVENTS:
        deleted = MOCK_EVENTS.pop(event_id)
        return f"SUCCESS: Cancelled meeting '{deleted['title']}' (ID: {event_id}). Time is now free."
    else:
        return f"ERROR: Event ID {event_id} not found."

if __name__ == "__main__":
    logger.info("Starting Google Calendar MCP Server...")
    # In MCP v2, run() with no arguments automatically defaults to stdio transport
    mcp.run()