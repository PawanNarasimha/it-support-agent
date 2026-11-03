import asyncio
from fastapi import FastAPI
from pydantic import BaseModel
from google.genai import types
from chat_service import execute_chat
from support_agent import runner, session_service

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

    # # Convert HTTP input into an ADK message
    # message = types.Content(
    #     role="user",
    #     parts=[types.Part.from_text(text=request.message)]
    # )

    # answer = ""

    # # Run our existing agent asynchronously
    # async for event in runner.run_async(
    #     user_id=request.user_id,
    #     session_id=request.session_id,
    #     new_message=message
    # ):
    #     if event.is_final_response():
    #         if event.content and event.content.parts:
    #             answer = "".join(
    #                 part.text or ""
    #                 for part in event.content.parts
    #             )
    answer = await execute_chat(
        request.message,
        request.user_id,
        request.session_id
    )

    return {"answer": answer}