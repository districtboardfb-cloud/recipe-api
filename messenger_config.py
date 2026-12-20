from pathlib import Path

# JHP Recipe Bot - Messenger Configuration
BASE_DIR = Path(__file__).resolve().parent
COOKIES_FILE_PATH = str(BASE_DIR / "cookies.json")

CLIENT_ID = "jhp_recipe_bot"
ACCOUNT_CONFIGURED = True

TARGET_GROUP_ID = "1536569725004174"
RESTRICT_TO_TARGET_GROUP = True  # Set to False later to allow any group the bot joins

AUTO_RECONNECT = True
RECONNECT_INITIAL_DELAY = 5
RECONNECT_MAX_DELAY = 60

LOG_LEVEL = "INFO"
