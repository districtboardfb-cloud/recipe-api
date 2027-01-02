import asyncio
import hashlib
import inspect
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from db import (
    get_messenger_recovery_cursor,
    is_messenger_message_processed,
    load_bot_session,
    mark_messenger_message_processed,
    save_bot_session,
    set_messenger_recovery_cursor,
)
from messenger_client import create_messenger_client
from messenger_config import (
    AUTO_RECONNECT,
    CLIENT_ID,
    COOKIES_FILE_PATH,
    RECONNECT_INITIAL_DELAY,
    RECONNECT_MAX_DELAY,
    RUNTIME_COOKIES_FILE_PATH,
    TARGET_GROUP_ID,
)
from messenger_sender import clear_messenger_client, send_message, set_messenger_loop
from messenger_adapter import handle_incoming_message

AUTH_ERROR_MARKERS = ("1357001", "not logged in", "please authenticate", "checkpoint")
COOKIE_SYNC_INTERVAL_SECONDS = 300
HEALTH_HEARTBEAT_SECONDS = 30


def _is_auth_failure(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(marker in msg for marker in AUTH_ERROR_MARKERS)


def _sha256_text(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _is_valid_cookies_json(content: str) -> bool:
    if not content or not content.strip():
        return False
    try:
        parsed = json.loads(content)
        return isinstance(parsed, (list, dict)) and len(parsed) > 0
    except Exception:
        return False


class MessengerManager:
    def __init__(self):
        self.client = None
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._stop_event: Optional[asyncio.Event] = None
        self._stopping = threading.Event()
        self._last_synced_hash: Optional[str] = None
        self._health_lock = threading.Lock()
        self._health = {
            "status": "unknown", "messenger": "unknown", "authenticated": None,
            "checked_at": None, "connected_since": None, "last_error": None,
        }

    def _set_health(self, status, messenger, authenticated, error=None):
        now = datetime.now(timezone.utc).isoformat()
        with self._health_lock:
            connected_since = self._health.get("connected_since")
            if status == "healthy" and connected_since is None:
                connected_since = now
            elif status != "healthy":
                connected_since = None
            self._health = {
                "status": status, "messenger": messenger, "authenticated": authenticated,
                "checked_at": now, "connected_since": connected_since, "last_error": error,
            }

    def get_health(self):
        with self._health_lock:
            return dict(self._health)

    async def _health_heartbeat(self):
        while not self._stopping.is_set():
            await asyncio.sleep(HEALTH_HEARTBEAT_SECONDS)
            self._set_health("healthy", "connected", True, None)

    def _prepare_runtime_cookies(self) -> bool:
        source = Path(COOKIES_FILE_PATH)
        source_text = source.read_text(encoding="utf-8") if source.is_file() else ""
        source_valid = _is_valid_cookies_json(source_text)
        source_hash = _sha256_text(source_text) if source_valid else None
        db_row = None
        try:
            db_row = load_bot_session(CLIENT_ID)
        except Exception as exc:
            print(f"[Messenger] Neon session lookup warning ({type(exc).__name__}); falling back to secret file.")
        db_cookies = (db_row or {}).get("cookies_json") or ""
        db_source_hash = (db_row or {}).get("source_hash")
        db_valid = _is_valid_cookies_json(db_cookies)
        chosen_cookies = None
        origin_label = ""
        if source_valid and source_hash != db_source_hash:
            chosen_cookies, origin_label = source_text, "Render Secret File (seeded to Neon)"
            try:
                save_bot_session(CLIENT_ID, chosen_cookies, source_hash=source_hash)
            except Exception as exc:
                print(f"[Messenger] Could not seed session to Neon ({type(exc).__name__})")
        elif db_valid:
            chosen_cookies, origin_label = db_cookies, "Neon PostgreSQL persisted session"
        elif source_valid:
            chosen_cookies, origin_label = source_text, "Secret File fallback"
            try:
                save_bot_session(CLIENT_ID, chosen_cookies, source_hash=source_hash)
            except Exception:
                pass
        if not chosen_cookies:
            print(f"[Messenger] No valid session data configured at {COOKIES_FILE_PATH}. Listener not started.")
            self._set_health("degraded", "disconnected", False, "No usable session data is configured.")
            return False
        target = Path(RUNTIME_COOKIES_FILE_PATH)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(chosen_cookies, encoding="utf-8")
        self._last_synced_hash = _sha256_text(chosen_cookies)
        print(f"[Messenger] Runtime session prepared from {origin_label}.")
        self._set_health("degraded", "connecting", None, None)
        return True

    def _sync_runtime_cookies_to_neon(self):
        target = Path(RUNTIME_COOKIES_FILE_PATH)
        if not target.is_file():
            return
        try:
            current_text = target.read_text(encoding="utf-8")
            if not _is_valid_cookies_json(current_text):
                return
            current_hash = _sha256_text(current_text)
            if current_hash == self._last_synced_hash:
                return
            save_bot_session(CLIENT_ID, current_text)
            self._last_synced_hash = current_hash
            print("[Messenger] Synced updated session state to Neon PostgreSQL.")
        except Exception as exc:
            print(f"[Messenger] Session sync warning ({type(exc).__name__})")

    def _invalidate_neon_session(self):
        try:
            save_bot_session(CLIENT_ID, "")
            self._last_synced_hash = None
        except Exception:
            pass

    async def _periodic_cookie_sync(self):
        while not self._stopping.is_set():
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=COOKIE_SYNC_INTERVAL_SECONDS)
                break
            except asyncio.TimeoutError:
                self._sync_runtime_cookies_to_neon()

    async def start(self):
        if self._thread and self._thread.is_alive():
            return
        if not self._prepare_runtime_cookies():
            return
        self._stopping.clear()
        ready = threading.Event()

        def _thread_target():
            loop = asyncio.SelectorEventLoop()
            asyncio.set_event_loop(loop)
            self._loop = loop
            self._stop_event = asyncio.Event()
            set_messenger_loop(loop)
            ready.set()
            try:
                loop.run_until_complete(self._run_supervisor())
            finally:
                self._sync_runtime_cookies_to_neon()
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                loop.close()
                set_messenger_loop(None)
                self._loop = None

        self._thread = threading.Thread(target=_thread_target, name="messenger-selector-thread", daemon=True)
        self._thread.start()
        ready.wait(timeout=5)
        print("[Messenger] Background SelectorEventLoop thread started.")

    async def stop(self):
        self._stopping.set()
        self._sync_runtime_cookies_to_neon()
        if self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(lambda: self._stop_event.set() if self._stop_event else None)
            fut = asyncio.run_coroutine_threadsafe(self._shutdown_client(), self._loop)
            try:
                await asyncio.wrap_future(fut)
            except Exception:
                pass
        if self._thread and self._thread.is_alive():
            await asyncio.to_thread(self._thread.join, 5)
        self._thread = None
        clear_messenger_client()
        if self.get_health()["status"] == "healthy":
            self._set_health("degraded", "disconnected", False, "Service is shutting down.")
        print("[Messenger] Listener stopped cleanly.")

    async def _run_supervisor(self):
        delay = RECONNECT_INITIAL_DELAY
        sync_task = asyncio.create_task(self._periodic_cookie_sync(), name="messenger-cookie-sync")
        try:
            while not self._stopping.is_set():
                try:
                    self._set_health("degraded", "connecting", None, None)
                    self.client = create_messenger_client()
                    print("[Messenger] Connecting to Facebook Messenger...")
                    await self._listen_forever(self.client)
                    self._set_health("degraded", "disconnected", False, "Messenger listener stopped.")
                    delay = RECONNECT_INITIAL_DELAY
                except asyncio.CancelledError:
                    break
                except Exception as exc:
                    print(f"[Messenger] Connection error ({type(exc).__name__}): {exc}")
                    if _is_auth_failure(exc):
                        self._set_health("degraded", "disconnected", False, "Messenger authentication failed.")
                        self._invalidate_neon_session()
                        print("[Messenger] Authentication failed. Re-authentication is required through the approved login process.")
                        break
                    self._set_health("degraded", "disconnected", None, type(exc).__name__)
                finally:
                    self._sync_runtime_cookies_to_neon()
                    await self._shutdown_client()
                if self._stopping.is_set() or not AUTO_RECONNECT:
                    break
                print(f"[Messenger] Reconnecting in {delay}s...")
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=delay)
                except asyncio.TimeoutError:
                    delay = min(delay * 2, RECONNECT_MAX_DELAY)
        finally:
            sync_task.cancel()
            try:
                await sync_task
            except asyncio.CancelledError:
                pass

    async def _recover_missed_messages(self, client):
        """Backfill eligible messages from the configured group after a reconnect."""
        thread_id = str(TARGET_GROUP_ID or "")
        if not thread_id:
            return

        try:
            cursor = await asyncio.to_thread(get_messenger_recovery_cursor, thread_id)
            collected = {}
            before = None
            scan_complete = False

            # Fetch backwards in pages until the saved cursor is reached.
            for _ in range(1000):
                batch = await client.fetch_thread_messages(
                    thread_id=thread_id,
                    message_limit=100,
                    before=before,
                )
                if not batch:
                    scan_complete = True
                    break

                valid = [
                    message for message in batch
                    if getattr(message, "timestamp", None) is not None
                ]
                for message in valid:
                    if int(message.timestamp) > cursor:
                        message_id = str(getattr(message, "id", "") or "")
                        if message_id:
                            collected[message_id] = message

                oldest = min((int(message.timestamp) for message in valid), default=None)
                if oldest is None or oldest <= cursor or len(batch) < 100:
                    scan_complete = True
                    break
                if before is not None and oldest >= before:
                    scan_complete = oldest <= cursor
                    break
                before = oldest

            if not scan_complete:
                print("[Messenger][Recovery] History scan reached its safety page limit. Cursor was not advanced.")
                return

            messages = sorted(collected.values(), key=lambda item: int(item.timestamp))
            recovered = 0

            for message in messages:
                message_id = str(getattr(message, "id", "") or "")
                sender_id = str(getattr(message, "sender_id", "") or "")
                text = getattr(message, "text", None)

                if not message_id:
                    continue

                already_processed = await asyncio.to_thread(
                    is_messenger_message_processed, message_id
                )
                bot_uid = str(getattr(client, "uid", "") or "")
                replied = getattr(message, "replied_to_message", None)
                replied_text = str(getattr(replied, "text", "") or "")
                is_prompt_reply = "You may type your recipe now without syntax" in replied_text
                is_recipe_command = bool(text and text.lstrip().startswith("!"))

                if (
                    not already_processed
                    and sender_id
                    and sender_id != bot_uid
                    and text
                    and (is_recipe_command or is_prompt_reply)
                ):
                    try:
                        await handle_incoming_message(message, send_message)
                        recovered += 1
                    except Exception as exc:
                        print(
                            f"[Messenger][Recovery] Could not process message {message_id}: "
                            f"{type(exc).__name__}: {exc}. Recovery will retry after reconnect."
                        )
                        return

                await asyncio.to_thread(
                    mark_messenger_message_processed, message_id, thread_id
                )
                await asyncio.to_thread(
                    set_messenger_recovery_cursor, thread_id, int(message.timestamp) - 1
                )

            if recovered:
                print(f"[Messenger][Recovery] Recovered {recovered} missed group messages.")
            else:
                print("[Messenger][Recovery] No eligible missed messages found.")

        except Exception as exc:
            # A history API failure must not prevent the live listener from reconnecting.
            print(f"[Messenger][Recovery] History scan unavailable ({type(exc).__name__}): {exc}")

    async def _listen_forever(self, client):
        if hasattr(client, "start") and inspect.iscoroutinefunction(client.start):
            await client.start()
        await self._recover_missed_messages(client)
        heartbeat_task = asyncio.create_task(self._health_heartbeat(), name="messenger-health-heartbeat")
        self._set_health("healthy", "connected", True, None)
        try:
            if hasattr(client, "listen") and inspect.iscoroutinefunction(client.listen):
                await client.listen()
            elif hasattr(client, "_run") and inspect.iscoroutinefunction(client._run):
                await client._run()
            else:
                raise RuntimeError("Unsupported fbchat_muqit.Client async entry method.")
        finally:
            heartbeat_task.cancel()
            try:
                await heartbeat_task
            except asyncio.CancelledError:
                pass

    async def _shutdown_client(self):
        client = self.client
        self.client = None
        if client is None:
            return
        for method_name in ("stop", "close", "disconnect"):
            method = getattr(client, method_name, None)
            if callable(method):
                try:
                    res = method()
                    if inspect.isawaitable(res):
                        await res
                except Exception:
                    pass
                break


messenger_manager = MessengerManager()
