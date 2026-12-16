
import asyncio
import json
from pathlib import Path

from app.support_agent import session_service
from app.chat_service import execute_chat_with_data


async def main():
    cases = json.loads(
        Path("evals/ticket_cases.json").read_text(encoding="utf-8")
    )

    passed = 0
    errors = 0
    user_id = "eval_user"

    for i, case in enumerate(cases):
        session_id = f"eval_ticket_{i}"

        # Each evaluation case gets a fresh conversation.
        await session_service.create_session(
            app_name="support_app",
            user_id=user_id,
            session_id=session_id
        )

        try:
            result = await execute_chat_with_data(
                case["input"],
                user_id,
                session_id
            )

            # Read the actual ADK execution history.
            session = await session_service.get_session(
                app_name="support_app",
                user_id=user_id,
                session_id=session_id
            )

            calls = [
                call
                for event in session.events
                for call in (event.get_function_calls() or [])
            ]

            tool_ok = any(
                call.name == case["expected_tool"]
                and call.args.get("ticket_id") == case["expected_ticket_id"]
                for call in calls
            )

            ticket = result.ticket

            result_ok = (
                ticket is not None
                and ticket.ticket_id == case["expected_ticket_id"]
                and ticket.status == case["expected_status"]
                and result.error is None
            )

            success = tool_ok and result_ok
            passed += int(success)

            print(
                f"{'PASS' if success else 'FAIL'} | "
                f"{case['expected_ticket_id']} | "
                f"tool={tool_ok} | result={result_ok}"
            )

        except Exception as exc:
            errors += 1
            print(
                f"ERROR | {case['expected_ticket_id']} | "
                f"{type(exc).__name__}: {exc}"
            )

    failed = len(cases) - passed - errors

    print(
        f"\nSummary: {passed} passed, "
        f"{failed} failed, {errors} errors "
        f"out of {len(cases)} cases"
    )


if __name__ == "__main__":
    asyncio.run(main())
