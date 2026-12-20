import asyncio
from types import SimpleNamespace

from messenger_adapter import handle_incoming_message


async def fake_send_to_thread(thread_id, message):
    print("\n========== SIMULATED GROUP MESSAGE ==========")
    print("Group ID:", thread_id)
    print("Message:", message)
    print("============================================\n")


async def main():

    event = SimpleNamespace(
        text="!request_recipe",
        sender_id="TEST_USER_001",
        thread_id="TEST_GROUP_001"
    )

    await handle_incoming_message(
        event,
        fake_send_to_thread
    )


asyncio.run(main())