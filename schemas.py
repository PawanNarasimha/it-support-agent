from typing import Literal
from pydantic import BaseModel, Field

class TicketResult(BaseModel):
    ticket_id:str = Field(description="IT support ticket ID")
    status: Literal["Resolved", "In Progress", "Not Found"]
    resolution: str
    
class ChatResponse(BaseModel):
    answer: str
    ticket: TicketResult | None = None
    error: str | None = None    