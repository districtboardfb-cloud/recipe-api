import asyncio
import hashlib
import inspect
import json
import threading
from pathlib import Path
from typing import Optional

from db import load_bot_session, save_bot_session
from messenger_client import create_messenger_client
from messenger_config import (
    AUTO_RECONNECT,
    CLIENT_ID,
    COOKIES_FILE_PATH,
    RECONNECT_INITIAL_DELAY,
    RECONNECT_MAX_DELAY,
    RUNTIME_COOKIES_FILE_PATH,
)
from messenger_sender import clear_messenger_client, set_messenger_loop

AUTH_ERROR_MARKERS = (
    "1357001",
    "not logged in",
    "please authenticate",
    "checkpoint",
)

COOKIE_SYNC_INTERVAL_SECONDS = 300  # Sync rotated runtime cookies to Neon every 5 minutes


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

    def _prepare_runtime_cookies(self) -> bool:
        """
        Load the newest valid cookies into RUNTIME_COOKIES_FILE_PATH:
        - If the Secret File changed since last seed, seed Neon with the fresh Secret File.
        - Otherwise, prefer the persisted Neon session (which keeps Facebook's rotated tokens).
        Never logs or prints cookie contents.
        """
        source = Path(COOKIES_FILE_PATH)
        source_text = source.read_text(encoding="utf-8") if source.is_file() else ""
        source_valid = _is_valid_cookies_json(source_text)
        source_hash = _sha256_text(source_text) if source_valid else None

        db_row = None
        try:
            db_row = load_bot_session(CLIENT_ID)
        except Exception as exc:
            print(f"[Messenger] Neon session lookup warning ({type(exc).__name__}); falling back to local secret file.")

        db_cookies = (db_row or {}).get("cookies_json") or ""
        db_source_hash = (db_row or {}).get("source_hash")
        db_valid = _is_valid_cookies_json(db_cookies)

        chosen_cookies = None
        origin_label = ""

        # Case 1: User updated Render Secret File with a brand-new cookies.json
        if source_valid and source_hash != db_source_hash:
            chosen_cookies = source_text
            origin_label = "Render Secret File (seeded to Neon)"
            try:
                save_bot_session(CLIENT_ID, chosen_cookies, source_hash=source_hash)
            except Exception as exc:
                print(f"[Messenger] Could not seed session to Neon ({type(exc).__name__})")

        # Case 2: Normal restart -> use latest rotated cookies persisted in Neon
        elif db_valid:
            chosen_cookies = db_cookies
            origin_label = "Neon PostgreSQL persisted session"

        # Case 3: Neon empty/invalid -> fall back to Secret File
        elif source_valid:
            chosen_cookies = source_text
            origin_label = "Secret File fallback"
            try:
                save_bot_session(CLIENT_ID, chosen_cookies, source_hash=source_hash)
            except Exception:
                pass

        if not chosen_cookies:
            print(f"[Messenger] No valid cookies found in Neon or at {COOKIES_FILE_PATH}. Listener not started.")
            return False

        target = Path(RUNTIME_COOKIES_FILE_PATH)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(chosen_cookies, encoding="utf-8")
        self._last_synced_hash = _sha256_text(chosen_cookies)
        print(f"[Messenger] Runtime cookies prepared from {origin_label}.")
        return True

    def _sync_runtime_cookies_to_neon(self):
        """If fbchat-muqit updated the runtime cookies file on disk, persist it to Neon."""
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
            print("[Messenger] Synced refreshed session cookies to Neon PostgreSQL.")
        except Exception as exc:
            print(f"[Messenger] Cookie sync warning ({type(exc).__name__})")

    def _invalidate_neon_session(self):
        """Clear expired session in Neon so next deploy re-seeds from updated Secret File."""
        try:
            save_bot_session(CLIENT_ID, "")
            self._last_synced_hash = None
        except Exception:
            pass

    async def _periodic_cookie_sync(self):
        """Background task inside the Messenger loop that persists rotated cookies to Neon."""
        while not self._stopping.is_set():
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=COOKIE_SYNC_INTERVAL_SECONDS)
                break
            except asyncio.TimeoutError:
                self._sync_runtime_cookies_to_neon()

    async def start(self):
        """Start the Messenger listener in a dedicated SelectorEventLoop thread."""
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

        self._thread = threading.Thread(
            target=_thread_target,
            name="messenger-selector-thread",
            daemon=True,
        )
        self._thread.start()
        ready.wait(timeout=5)
        print("[Messenger] Background SelectorEventLoop thread started.")

    async def stop(self):
        """Gracefully stop the listener thread and flush cookies to Neon."""
        self._stopping.set()
        self._sync_runtime_cookies_to_neon()

        if self._loop and self._loop.is_running():
            def _trigger_stop():
                if self._stop_event:
                    self._stop_event.set()

            self._loop.call_soon_threadsafe(_trigger_stop)
            fut = asyncio.run_coroutine_threadsafe(self._shutdown_client(), self._loop)
            try:
                await asyncio.wrap_future(fut)
            except Exception:
                pass

        if self._thread and self._thread.is_alive():
            await asyncio.to_thread(self._thread.join, 5)

        self._thread = None
        clear_messenger_client()
        print("[Messenger] Listener stopped cleanly.")

    async def _run_supervisor(self):
        """Run the client and reconnect with exponential backoff on transient drops only."""
        delay = RECONNECT_INITIAL_DELAY
        sync_task = asyncio.create_task(self._periodic_cookie_sync(), name="messenger-cookie-sync")

        try:
            while not self._stopping.is_set():
                try:
                    self.client = create_messenger_client()
                    print("[Messenger] Connecting to Facebook Messenger...")
                    await self._listen_forever(self.client)
                    delay = RECONNECT_INITIAL_DELAY
                except asyncio.CancelledError:
                    break
                except Exception as exc:
                    print(f"[Messenger] Connection error ({type(exc).__name__}): {exc}")
                    if _is_auth_failure(exc):
                        self._invalidate_neon_session()
                        print(
                            "[Messenger] Authentication invalidated by Facebook (1357001). "
                            "Auto-reconnect halted and expired Neon session cleared. "
                            "Export fresh cookies, update your Render Secret File, and redeploy."
                        )
                        break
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

    async def _listen_forever(self, client):
        """Invoke the async start/listen coroutine on fbchat-muqit Client."""
