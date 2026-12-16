import time
import json
from google.genai import types
from .support_agent import runner, setup_session, logger
from .schemas import TicketResult, ChatResponse, CalendarResult

async def execute_chat_with_data(prompt: str, user_id: str ,session_id: str ) ->str:
    formatted_message = types.Content(
                role="user",
                parts=[types.Part.from_text(text=prompt)]
            )
    answer = ""
    ticket = None
    tool_error = None
    calendar = None

    request_started_at = time.perf_counter()
    tool_call_count = 0
    tool_result_count = 0
    model_call_count = 0
    input_token_count = 0
    output_token_count = 0
    # Strict keyword arguments
    response_stream = runner.run_async(
        new_message=formatted_message,  # Pass the structured data type
        user_id=user_id, 
        session_id=session_id
    )
    
    # print("Agent: ", end="", flush=True)
    
    async for event in response_stream:
        # Capture model token usage
        usage = getattr(event, "usage_metadata", None)

        if usage is not None:
            model_call_count += 1
            input_tokens = usage.prompt_token_count or 0
            output_tokens = usage.candidates_token_count or 0
            model_total_tokens = usage.total_token_count or (
                input_tokens + output_tokens
            )

            input_token_count += input_tokens
            output_token_count += output_tokens

            logger.info(
                "model_usage input_tokens=%d "
                "output_tokens=%d total_tokens=%d",
                input_tokens,
                output_tokens,
                model_total_tokens
            )
        total_tokens = input_token_count + output_token_count
        function_calls = event.get_function_calls()
        tool_call_count += len(function_calls)

        # 1. Detect tools requested by the LLM
        for call in function_calls:
            logger.info(
                "tool_call_requested tool=%s args = %r",
                call.name,
                call.args
            )

        # 2. Detect results returned by Python tools
        function_responses = event.get_function_responses()
        tool_result_count += len(function_responses)
        for response in function_responses:
            logger.info(
                "tool_result_received tool=%s",
                response.name
            )
            if response.name == "get_ticket_status":
                data = response.response
                if data.get("error"):            
                    tool_error = data["error"]
                    logger.error("ticket_tool_error=%s", tool_error)
                else:
                    ticket = TicketResult.model_validate(data)

          # --- NEW: Handle Calendar MCP Tools ---
            elif response.name in ["check_calendar_availability", "block_calendar_timeslot", "cancel_calendar_meeting"]:
                try:
                    # MCP tools often return a string or a dict. Normalize to string for details.
                    raw_output = response.response
                    if isinstance(raw_output, dict):
                        raw_output = json.dumps(raw_output)
                    elif not isinstance(raw_output, str):
                        raw_output = str(raw_output)
                        
                    calendar = CalendarResult(
                        action=response.name,
                        details={"raw_output": raw_output}
                    )
                    logger.info("calendar_tool_success action=%s", response.name)
                except Exception as e:
                    logger.error("Failed to parse calendar tool result: %s", e)
            # --------------------------------------
        # 3. Detect errors
        error_code = getattr(event, "error_code", None)
        error_message = getattr(event, "error_message", None)

        if error_code or error_message:
            logger.error(
                "agent_event_error code=%s message=%s",
                error_code,
                error_message
            )

        # 4. Display agent text
        if event.is_final_response():
            if event.content and event.content.parts:
                response_text = "".join(
                    part.text
                    for part in event.content.parts
                    if part.text
                        )

                if response_text:
                    answer = response_text

        # 5. Detect completion
        if event.is_final_response():
            logger.info("agent_response_completed=%s", event.author)

        request_duration = time.perf_counter() - request_started_at
    logger.info(
        
        "request_metrics duration_seconds=%.3f "
        "model_calls=%d "
        "tool_calls=%d "
        "tool_results=%d "
        "input_tokens=%d "
        "output_tokens=%d "
        "total_tokens=%d",
        request_duration,
        model_call_count,
        tool_call_count,
        tool_result_count,
        input_token_count,
        output_token_count,
        total_tokens 
        )
    if tool_error:
        return ChatResponse(
            answer="Ticket details are unavailable due to an internal data error.",
            ticket=None,
            calendar=None,
            error=tool_error
        )

    return ChatResponse(answer=answer, ticket= ticket, calendar=calendar, error=None)


async def execute_chat(
    prompt: str,
    user_id: str,
    session_id: str
) -> str:

    result = await execute_chat_with_data(
        prompt, user_id, session_id
    )

    return result.answer

