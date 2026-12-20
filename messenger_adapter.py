from commands import PROMPT_MESSAGE, process_message

def _is_reply_to_recipe_prompt(event_data) -> bool:
    """Check if the user is directly replying to the bot's PROMPT_MESSAGE."""
    replied = getattr(event_data, "replied_to_message", None)
    if replied is None:
        return False

    replied_text = str(getattr(replied, "text", "") or "")
    return "You may type your recipe now without syntax" in replied_text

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
    reply_to_id = getattr(event_data, "id", None)

    if not message:
        return

    # If user replied directly to the bot's !recipe prompt with a dish name (e.g., "Paella"),
    # route it as "!request_recipe <dish>" without needing a pending-state store.
    if not message.lstrip().startswith("!") and _is_reply_to_recipe_prompt(event_data):
        dish = message.strip()
        if dish:
            message = f"!request_recipe {dish}"

    async def send_message(recipient_id, text):
        await send_to_thread(thread_id, text, reply_to_id=reply_to_id)

    await process_message(
        message,
        user_id,
        user_id,
        send_message,
        thread_id=thread_id
    )
