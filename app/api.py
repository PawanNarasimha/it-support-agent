import asyncio
from fastapi import FastAPI
from pydantic import BaseModel
from google.genai import types
from .chat_service import execute_chat_with_data
from .support_agent import runner, session_service
from .schemas import TicketResult
from fastapi import HTTPException

app = FastAPI(title="IT Support Agent API")


class ChatRequest(BaseModel):
    message: str
    user_id: str = "demo-user"
    session_id: str = "demo-session"


@app.post("/chat")
async def chat(request: ChatRequest):

    # Reuse the session if it exists
    session = await session_service.get_session(
        app_name="support_app",
        user_id=request.user_id,
        session_id=request.session_id
    )

    if session is None:
        await session_service.create_session(
            app_name="support_app",
            user_id=request.user_id,
            session_id=request.session_id
        )

    result = await execute_chat_with_data(
        request.message,
        request.user_id,
        request.session_id
    )
    if result.error:
        raise HTTPException(
            status_code=( 400 if result.error == "INVALID_TICKET_ID" else 500),
            detail={
                "code": result.error,
                "message": result.answer
            }
        )

    return result