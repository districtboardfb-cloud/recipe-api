
import asyncio

from db import save_user, activate_reminder, deactivate_reminder, get_active_reminders


async def main():

    user_id = await asyncio.to_thread(
        save_user,
        "TEST_STOP_001",
        "JHP Stop Test"
    )

    await asyncio.to_thread(activate_reminder, user_id)

    print("REMINDER ACTIVATED!")

    await asyncio.to_thread(deactivate_reminder, user_id)

    print("REMINDER DEACTIVATED!")

    reminders = await asyncio.to_thread(get_active_reminders)

    matching = [
        reminder for reminder in reminders
        if reminder["user_id"] == user_id
    ]

    if not matching:
        print("SUCCESS: No active reminder found!")
    else:
        print("FAILED: Reminder is still active!")


asyncio.run(main())
