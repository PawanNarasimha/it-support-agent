import asyncio
import os
from .chat_service import execute_chat
from .support_agent import setup_session

from pydantic import ValidationError
from .schemas import TicketResult



async def main():
    print("IT Support Agent initialized. Type 'exit' to quit.")
    current_session = "terminal_03"
    current_user = "pawan"
    app_id = "support_app"


    await setup_session(app_id, current_user, current_session)
    
    while True:
        prompt = input("\nUser: ").strip()
        if not prompt:
            continue
        if prompt.lower() == 'exit':
            break
        
        answer = await execute_chat(prompt, current_user, current_session)

        if os.getenv("SUPPORT_WORKFLOW") == "structured":
            try:
                ticket = TicketResult.model_validate_json(answer)

                print("Ticket:", ticket.ticket_id)
                print("Status:", ticket.status)
                print("Resolution:", ticket.resolution)

            except ValidationError as error:
                print("Invalid structured response:", error)

        else:
            print(f"Agent: {answer}")



if __name__ == "__main__":
    asyncio.run(main())