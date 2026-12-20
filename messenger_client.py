from fbchat_muqit import Client, EventType, Message
from messenger_adapter import handle_incoming_message
from messenger_config import (
    COOKIES_FILE_PATH,
    LOG_LEVEL,
    RESTRICT_TO_TARGET_GROUP,
    TARGET_GROUP_ID,
)
from messenger_sender import send_message, set_messenger_client


def create_messenger_client() -> Client:
    """Instantiate the fbchat-muqit Client using the configured cookies file path."""
    client = Client(
        cookies_file_path=COOKIES_FILE_PATH,
        log_level=LOG_LEVEL,
    )
    register_message_listener(client)
    return client


def _extract_message(args, kwargs):
    for candidate in list(args) + list(kwargs.values()):
        if all(hasattr(candidate, f) for f in ("text", "sender_id", "thread_id")):
            return candidate
    return None


def register_message_listener(client: Client):
    """Register the incoming group-message listener on the Client."""
    set_messenger_client(client)

    async def _handle_event(*args, **kwargs):
        print(
    f"[Messenger][DEBUG] Callback fired. "
    f"Args: {[type(arg).__name__ for arg in args]}, "
    f"Kwargs: {list(kwargs.keys())}"
)
        message = _extract_message(args, kwargs)
        if message is None:
            return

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
            msg_id = getattr(message, "id", None) or getattr(message, "mid", None)
            print(f"[Messenger][CMD] thread={thread_id} user={sender_id} id={msg_id} raw_text={text!r}")

        try:
            await handle_incoming_message(message, send_message)
        except Exception as exc:
            print(f"[Messenger] Error handling message in {thread_id}: {type(exc).__name__}: {exc}")

    try:
        client.event(EventType.MESSAGE)(_handle_event)
    except TypeError:
        client.event(_handle_event)

    return _handle_event
