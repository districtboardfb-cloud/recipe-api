import asyncio
import inspect

_messenger_client = None
_messenger_loop = None
MAX_MESSAGE_LENGTH = 1900


def set_messenger_client(client):
    """Register the connected Messenger client."""
    global _messenger_client
    _messenger_client = client


def set_messenger_loop(loop):
    """Register the event loop owning the Messenger client."""
    global _messenger_loop
    _messenger_loop = loop


def clear_messenger_client():
    """Clear the Messenger client reference on shutdown."""
    global _messenger_client
    _messenger_client = None


def _chunk_text(text: str, limit: int = MAX_MESSAGE_LENGTH) -> list[str]:
    """Split long recipe responses cleanly on newlines without exceeding Messenger limits."""
    if len(text) <= limit:
        return [text]

    chunks = []
    remaining = text
    while len(remaining) > limit:
        split_at = remaining.rfind("\n", 0, limit)
        if split_at == -1:
            split_at = remaining.rfind(" ", 0, limit)
        if split_at == -1:
            split_at = limit
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()

    if remaining:
        chunks.append(remaining)
    return chunks


async def _send_single(thread_id: str, chunk: str, reply_to_id=None):
    kwargs = {
        "text": chunk,
        "thread_id": thread_id,
    }

    if reply_to_id:
        try:
            sig = inspect.signature(_messenger_client.send_message)
            for candidate_param in ("reply_to_id", "reply_to", "message_id"):
                if candidate_param in sig.parameters:
                    kwargs[candidate_param] = reply_to_id
                    break
        except (ValueError, TypeError):
            pass

    result = _messenger_client.send_message(**kwargs)
    if inspect.isawaitable(result):
        return await result
    return result


async def _send_on_messenger_loop(thread_id: str, chunks: list[str], reply_to_id=None):
    last_result = None
    for idx, chunk in enumerate(chunks):
        target_reply = reply_to_id if idx == 0 else None
        last_result = await _send_single(thread_id, chunk, reply_to_id=target_reply)
    return last_result


async def send_message(thread_id, message, reply_to_id=None):
    """Send a message (optionally replying to a specific message ID) to a Messenger thread."""
    if _messenger_client is None:
        raise RuntimeError("Messenger client has not been initialized.")

    if not message:
        return None

    chunks = _chunk_text(str(message))
    target_thread = str(thread_id)
    current_loop = asyncio.get_running_loop()

    if _messenger_loop is not None and _messenger_loop.is_running() and current_loop is not _messenger_loop:
        future = asyncio.run_coroutine_threadsafe(
            _send_on_messenger_loop(target_thread, chunks, reply_to_id=reply_to_id),
            _messenger_loop,
        )
        last_result = await asyncio.wrap_future(future)
    else:
        last_result = await _send_on_messenger_loop(target_thread, chunks, reply_to_id=reply_to_id)

    print(f"[Messenger] Sent response to group {thread_id}")
    return last_result
