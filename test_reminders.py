
import asyncio

from db import (
    save_user,
    activate_reminder,
    get_connection
)
from reminders import reminder_worker


async def fake_send_message(thread_id, message):
    print("\n========== SIMULATED GROUP REMINDER ==========")
    print("Destination Group:", thread_id)
    print("Message:", message)
    print("==============================================\n")


async def main():

    user_id = await asyncio.to_thread(
        save_user,
        "TEST_REMINDER_001",
        "JHP Reminder Test"
    )

    await asyncio.to_thread(
        activate_reminder,
        user_id,
        "TEST_REMINDER_GROUP_001"
    )

    def make_due():
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE reminders
                SET next_reminder_at = NOW() - INTERVAL '1 minute'
                WHERE user_id = %s
                """,
                (user_id,)
            )

    await asyncio.to_thread(make_due)

    print("Group reminder test started!")

    worker = asyncio.create_task(
        reminder_worker(fake_send_message)
    )

    await asyncio.sleep(35)

    worker.cancel()

    try:
        await worker
    except asyncio.CancelledError:
        pass

    print("Group reminder test finished!")


asyncio.run(main())
