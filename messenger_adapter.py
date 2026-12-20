
from commands import process_message


async def handle_incoming_message(event_data, send_to_thread):
    message = event_data.text
    user_id = str(event_data.sender_id)
    thread_id = str(event_data.thread_id)

    replied_to_message_id = getattr(
        event_data,
        "replied_to_message_id",
        None
    )

    if not message:
        return

    async def send_message(recipient_id, text, reply_to_id=None):
        return await send_to_thread(
            thread_id,
            text,
            reply_to_id=reply_to_id
        )

    await process_message(
        message,
        user_id,
        user_id,
        send_message,
        thread_id=thread_id,
        replied_to_message_id=replied_to_message_id
    )
