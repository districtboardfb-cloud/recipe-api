
import asyncio

from db import (
    get_active_reminders,
    mark_reminder_sent
)

REMINDER_INTERVAL = 40 * 60


async def reminder_worker(send_message):

    while True:
        try:
            reminders = await asyncio.to_thread(
                get_active_reminders
            )

            from datetime import datetime, timezone
            now = datetime.now(timezone.utc)

            for reminder in reminders:

                if reminder["next_reminder_at"] > now:
                    continue

                thread_id = reminder["thread_id"]
                user_name = reminder["display_name"] or "there"

                if not thread_id:
                    print(
                        "Reminder skipped: missing group thread ID",
                        reminder["id"]
                    )
                    continue

                message = (
                    f"@{user_name} You haven't requested a recipe yet!\n\n"
                    "Send !request_recipe followed by your desired recipe "
                    "to get started."
                )

                try:
                    await send_message(thread_id, message)

                    await asyncio.to_thread(
                        mark_reminder_sent,
                        reminder["id"]
                    )

                except Exception as error:
                    print("Reminder sending error:", error)

        except Exception as error:
            print("Reminder worker error:", error)

        await asyncio.sleep(30)


async def start_reminder(
    user_id,
    user_name,
    send_message,
    thread_id=None
):
    from db import save_user, activate_reminder

    database_user_id = await asyncio.to_thread(
        save_user,
        user_id,
        user_name
    )

    await asyncio.to_thread(
        activate_reminder,
        database_user_id,
        thread_id
    )

    print("REMINDER ACTIVATED:", user_id)


async def stop_reminder(user_id):

    from db import save_user, deactivate_reminder

    database_user_id = await asyncio.to_thread(
        save_user,
        user_id
    )

    await asyncio.to_thread(
        deactivate_reminder,
        database_user_id
    )

    print("REMINDER DEACTIVATED:", user_id)
