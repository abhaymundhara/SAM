# config/settings.py
import os
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).parent.parent
DB_PATH = os.path.expanduser("~/Library/Messages/chat.db")
PROMPT_FILE = BASE_DIR / "prompt.txt"
ALLOWED_USERS_FILE = BASE_DIR / "data" / "allowed_users.json"

# Assistant settings
ASSISTANT_NAME = "SAM"
DEFAULT_SELF_NUMBER = "Me"
MESSAGE_LIMIT = 20

# Ollama settings
OLLAMA_MODEL = "gemma2:2b"  # or "mistral", "neural-chat", etc.
OLLAMA_HOST = "http://localhost:11434"

# Feature flags
ENABLE_CALENDAR = False  # Disabled as per simplification
ENABLE_TASKS = True
ENABLE_WEB_SEARCH = True
ENABLE_ANALYTICS = True
ENABLE_ENTERTAINMENT = False  # Disabled as per simplification

# Privacy settings
STORE_CONVERSATIONS = True
MAX_CONVERSATION_HISTORY = 50
AUTO_DELETE_DAYS = 30

# Timing settings
MESSAGE_CHECK_INTERVAL = 5  # seconds
REMINDER_CHECK_INTERVAL = 60  # seconds

# Activation keyword
ACTIVATION_KEYWORD = "hey SAM"