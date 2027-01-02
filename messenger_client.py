import asyncio

from fbchat_muqit import Client, EventType, Message
from messenger_adapter import handle_incoming_message
from messenger_config import (
    LOG_LEVEL,
    RESTRICT_TO_TARGET_GROUP,
    RUNTIME_COOKIES_FILE_PATH,
    TARGET_GROUP_ID,
    USER_AGENT,
)
from messenger_sender import send_message, set_messenger_client
from db import (
    is_messenger_message_processed,
    mark_messenger_message_processed,
    set_messenger_recovery_cursor,
)

def create_messenger_client() -> Client:
    """Instantiate the fbchat-muqit Client using the writable runtime cookies file."""
    client = Client(
        cookies_file_path=RUNTIME_COOKIES_FILE_PATH,
        userAgent=USER_AGENT,
        log_level=LOG_LEVEL,
    )
    register_message_listener(client)
    return client

def register_message_listener(client: Client):
    """Register the incoming group-message listener on the Client."""
    set_messenger_client(client)

    @client.event(EventType.MESSAGE)
    async def on_message(message: Message):
        bot_uid = str(getattr(client, "uid", "") or "")
        sender_id = str(getattr(message, "sender_id", "") or "")
        thread_id = str(getattr(message, "thread_id", "") or "")
        thread_type = getattr(message, "thread_type", None)
        text = getattr(message, "text", None)

        if not sender_id or (bot_uid and sender_id == bot_uid):
            return

        if not text:
            return

        if thread_type is not None and "GROUP" not in str(thread_type).upper():
            return

        if RESTRICT_TO_TARGET_GROUP and TARGET_GROUP_ID and thread_id != str(TARGET_GROUP_ID):
            return

        if text.startswith("!"):
            print(f"[Messenger][CMD] thread={thread_id} user={sender_id} id={message.id} raw_text={text!r}")

        message_id = str(getattr(message, "id", "") or "")
        timestamp_ms = getattr(message, "timestamp", None)

        try:
            if message_id and await asyncio.to_thread(is_messenger_message_processed, message_id):
                return

            await handle_incoming_message(message, send_message)

            if message_id:
                await asyncio.to_thread(mark_messenger_message_processed, message_id, thread_id)
            if timestamp_ms is not None:
                await asyncio.to_thread(set_messenger_recovery_cursor, thread_id, int(timestamp_ms) - 1)
        except Exception as exc:
            print(f"[Messenger] Error handling message in {thread_id}: {type(exc).__name__}: {exc}")

    return on_message
