from commands import process_message

async def handle_incoming_message(
    event_data,
    send_to_thread
):
    """
    Processes an incoming group message event and replies directly
    to the message that triggered the command.
    """

    message = event_data.text
    user_id = event_data.sender_id
    thread_id = event_data.thread_id
    reply_to_id = (
        getattr(event_data, "id", None)
        or getattr(event_data, "mid", None)
        or getattr(event_data, "message_id", None)
    )

    if not message:
        return

    async def send_message(recipient_id, text):
        await send_to_thread(thread_id, text, reply_to_id=reply_to_id)

    await process_message(
        message,
        user_id,
        user_id,
        send_message,
        thread_id=thread_id
    )
