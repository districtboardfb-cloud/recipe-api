
import asyncio
from types import SimpleNamespace

from messenger_adapter import handle_incoming_message


async def fake_send_to_thread(thread_id, message):
    print("\n========== SIMULATED GROUP MESSAGE ==========")
    print("Destination Group:", thread_id)
    print("Message:", message)
    print("============================================\n")


async def main():

    event = SimpleNamespace(
        text="!request_recipe expired old shit diarrhea",
        sender_id="TEST_RECIPE_USER",
        thread_id="TEST_RECIPE_GROUP"
    )

    print("Starting full group recipe test...")

    await handle_incoming_message(
        event,
        fake_send_to_thread
    )

    print("\nFull group recipe test finished!")


asyncio.run(main())
