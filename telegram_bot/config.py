import os
from dotenv import load_dotenv

# Load environment variables from a .env file
load_dotenv()

# Telegram Bot Token
# WARNING: Do not hardcode this value here. Use environment variables.
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TOKEN:
    raise ValueError("No TELEGRAM_BOT_TOKEN found in environment variables")

# Moderator's Telegram User ID
# The moderator must start a chat with the bot to get their ID.
# For now, this is loaded from .env
MODERATOR_ID = os.getenv("MODERATOR_USER_ID")
if not MODERATOR_ID:
    raise ValueError("No MODERATOR_USER_ID found in environment variables")
# Ensure it's an integer
try:
    MODERATOR_ID = int(MODERATOR_ID)
except ValueError:
    raise ValueError("MODERATOR_USER_ID must be a valid integer")

# Moderator's Telegram Username
MODERATOR_USERNAME = os.getenv("MODERATOR_USERNAME")
if not MODERATOR_USERNAME:
    raise ValueError("No MODERATOR_USERNAME found in environment variables")

# Link to the event chat
CHAT_LINK = os.getenv("EVENT_CHAT_LINK")
if not CHAT_LINK:
    raise ValueError("No EVENT_CHAT_LINK found in environment variables")

# Path to the program text file
PROGRAM_FILE = os.getenv("PROGRAM_TEXT_SOURCE")
if not PROGRAM_FILE:
    raise ValueError("No PROGRAM_TEXT_SOURCE found in environment variables")

# Database file name
DB_NAME = os.getenv("DATABASE_NAME")
if not DB_NAME:
    raise ValueError("No DATABASE_NAME found in environment variables")

# States for ConversationHandler
(
    ASK_FIRST_NAME,
    ASK_LAST_NAME,
    ASK_PHONE,
    MAIN_MENU
) = range(4)

# Callback data for inline buttons
CALLBACK_ACKNOWLEDGE = "ACK"
CALLBACK_ASK_QUESTION = "ASK"
CALLBACK_GET_CHAT_LINK = "CHAT"
CALLBACK_CHANGE_DATA = "CHANGE_DATA"
CALLBACK_SHOW_PROGRAM = "SHOW_PROGRAM"
