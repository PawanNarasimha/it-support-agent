from typing import Literal
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any

class TicketResult(BaseModel):
    ticket_id:str = Field(description="IT support ticket ID")
    status: Literal["Resolved", "In Progress", "Not Found"]
    resolution: str

class CalendarResult(BaseModel):
    action: str  # e.g., "availability_checked", "timeslot_blocked", "meeting_cancelled"
    details: Dict[str, Any]  # e.g., {"available_slots": [...]} or {"event_id": "evt_003", "title": "Deep Work"}

class ChatResponse(BaseModel):
    answer: str
    ticket: Optional[TicketResult] = None
    calendar: Optional[CalendarResult] = None
    error: Optional[str] = None    

