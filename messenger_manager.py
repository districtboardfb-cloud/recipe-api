import asyncio
import inspect
import shutil
import threading
from pathlib import Path
from typing import Optional

from messenger_client import create_messenger_client
from messenger_config import (
    AUTO_RECONNECT,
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

def _is_auth_failure(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(marker in msg for marker in AUTH_ERROR_MARKERS)

class MessengerManager:
    def __init__(self):
        self.client = None
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._stop_event: Optional[asyncio.Event] = None
        self._stopping = threading.Event()

    def _prepare_runtime_cookies(self) -> bool:
        """Copy source cookies file to a writable runtime path without inspecting contents."""
        source = Path(COOKIES_FILE_PATH)
        if not source.is_file():
            print(f"[Messenger] Cookies file not found at {COOKIES_FILE_PATH}. Listener not started.")
            return False

        target = Path(RUNTIME_COOKIES_FILE_PATH)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        return True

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
        """Gracefully stop the listener thread and clean up client resources."""
        self._stopping.set()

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
                    print(
                        "[Messenger] Authentication invalidated by Facebook (1357001). "
                        "Auto-reconnect halted to protect the account. "
                        "Approve any security alert on the bot account, export fresh cookies, "
                        "and update your Render Secret File before redeploying."
                    )
                    break
            finally:
                await self._shutdown_client()

            if self._stopping.is_set() or not AUTO_RECONNECT:
                break

            print(f"[Messenger] Reconnecting in {delay}s...")
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=delay)
            except asyncio.TimeoutError:
                delay = min(delay * 2, RECONNECT_MAX_DELAY)

    async def _listen_forever(self, client):
        """Invoke the async start/listen coroutine on fbchat-muqit Client."""
        if hasattr(client, "start") and inspect.iscoroutinefunction(client.start):
            await client.start()

        if hasattr(client, "listen") and inspect.iscoroutinefunction(client.listen):
            await client.listen()
        elif hasattr(client, "_run") and inspect.iscoroutinefunction(client._run):
            await client._run()
        else:
            raise RuntimeError("Unsupported fbchat_muqit.Client async entry method.")

    async def _shutdown_client(self):
        """Close active network sessions on the client if supported."""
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
