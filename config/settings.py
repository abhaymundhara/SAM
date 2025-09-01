

import os

from pathlib import Path




BASE_DIR = Path(__file__).parent.parent

DB_PATH = os.path.expanduser("~/Library/Messages/chat.db")

PROMPT_FILE = BASE_DIR / "prompt.txt"

ALLOWED_USERS_FILE = BASE_DIR / "data" / "allowed_users.json"




ASSISTANT_NAME = "SAM"

DEFAULT_SELF_NUMBER = "Me"

MESSAGE_LIMIT = 20




OLLAMA_MODEL = "gemma2:2b"

OLLAMA_HOST = "http://localhost:11434"




ENABLE_CALENDAR = False

ENABLE_TASKS = True

ENABLE_WEB_SEARCH = True

ENABLE_ANALYTICS = True

ENABLE_ENTERTAINMENT = False




STORE_CONVERSATIONS = True

MAX_CONVERSATION_HISTORY = 50

AUTO_DELETE_DAYS = 30




MESSAGE_CHECK_INTERVAL = 5

REMINDER_CHECK_INTERVAL = 60




ACTIVATION_KEYWORD = "hey SAM"
