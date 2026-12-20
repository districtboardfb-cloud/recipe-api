
import asyncio

from commands import process_message
from messenger_sender import send_message


async def main():

    await process_message(
        "!request_recipe",
        "TEST_COMMAND_USER",
        "JHP Command Test",
        send_message
    )

    print("\nChecking reminder database...")

    from db import save_user, get_active_reminders

    user_id = await asyncio.to_thread(
        save_user,
        "TEST_COMMAND_USER",
        "JHP Command Test"
    )

    reminders = await asyncio.to_thread(
        get_active_reminders
    )

    found = [
        reminder for reminder in reminders
        if reminder["user_id"] == user_id
    ]

    if found:
        print("SUCCESS: Command activated the reminder!")
    else:
        print("FAILED: No active reminder found!")


asyncio.run(main())
