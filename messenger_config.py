import os
import tempfile
from pathlib import Path

# JHP Recipe Bot - Messenger Configuration
BASE_DIR = Path(__file__).resolve().parent
RENDER_SECRET_COOKIES = Path("/etc/secrets/cookies.json")
LOCAL_COOKIES = BASE_DIR / "cookies.json"

COOKIES_FILE_PATH = os.getenv(
    "COOKIES_FILE_PATH",
    str(RENDER_SECRET_COOKIES if RENDER_SECRET_COOKIES.is_file() else LOCAL_COOKIES),
)

# Writable runtime copy so fbchat-muqit can update session state on read-only mounts (e.g., Render)
RUNTIME_COOKIES_FILE_PATH = str(Path(tempfile.gettempdir()) / "jhp_messenger_cookies.json")

CLIENT_ID = "jhp_recipe_bot"
ACCOUNT_CONFIGURED = True

TARGET_GROUP_ID = "1590777489231956"
RESTRICT_TO_TARGET_GROUP = True  # Responds to the group that was provided in the value of TARGET_GROUP_ID. (1536569725004174)

AUTO_RECONNECT = True
RECONNECT_INITIAL_DELAY = 5
RECONNECT_MAX_DELAY = 60

LOG_LEVEL = "INFO"
