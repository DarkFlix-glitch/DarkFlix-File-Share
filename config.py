# (©)Shiva Tiwari | DarkFlix Edition

import os
import logging
import tempfile
from dotenv import load_dotenv
from logging.handlers import RotatingFileHandler

load_dotenv()


def _get_env(key: str, default: str = "") -> str:
    val = os.environ.get(key)
    if val is None:
        return default
    return val.strip()


def _parse_int_env(key: str, default: int | None = None, required: bool = False) -> int:
    raw = _get_env(key, "")
    if raw == "":
        if required:
            raise ValueError(f"Missing required environment variable: {key}")
        if default is not None:
            return default
        raise ValueError(f"Environment variable {key} must be an integer.")
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"Environment variable {key} must be a valid integer, got: {raw!r}") from exc


def _parse_bool_env(key: str, default: bool = False) -> bool:
    raw = _get_env(key, "").lower()
    if raw == "":
        return default
    if raw in ("true", "1", "yes", "on"):
        return True
    if raw in ("false", "0", "no", "off"):
        return False
    return default


# Bot token @Botfather (DarkFlix - Shiva Tiwari)
TG_BOT_TOKEN = _get_env("9089813093:AAG2ATxqULq7bFBIyF5wil0jd7iEQRnpFhg", "")

# Your API ID from my.telegram.org
APP_ID = _parse_int_env("38532278", required=True)

# Your API Hash from my.telegram.org
API_HASH = _get_env("cf66fdfde13c4ebec1473c3886441274", "")

# Your db channel Id
CHANNEL_ID = _parse_int_env("-1006042392872", required=True)

# OWNER ID
OWNER_ID = _parse_int_env("8252506922", required=True)

# Port
PORT = _get_env("PORT", "8080") or "8080"

# Database
DB_URI = _get_env("mongodb+srv://Vjvivivuvuv77123:darkflixai@cluster0.xlzf1fn.mongodb.net/?retryWrites=true&w=majority", "")
DB_NAME = _get_env("DATABASE_NAME", "darkflix_filesharebot") or "darkflix_filesharebot"

# force sub channel id, if you want enable force sub
FORCE_SUB_CHANNEL = _parse_int_env("FORCE_SUB_CHANNEL", default=0)
JOIN_REQUEST_ENABLE = os.environ.get("JOIN_REQUEST_ENABLED", None)

TG_BOT_WORKERS = _parse_int_env("TG_BOT_WORKERS", default=4)

# start message
START_PIC = _get_env("START_PIC", "")
START_MSG = os.environ.get(
    "START_MESSAGE",
    "⚡ <b>DarkFlix File Share</b>\n\nHello {first}\n\nI can store private files in Specified Channel and other users can access it from special link.\n\n<i>Managed by Shiva Tiwari</i>",
)

ADMINS: list[int] = []
try:
    for x in _get_env("ADMINS", "").split():
        ADMINS.append(int(x))
except ValueError as exc:
    raise ValueError("Your Admins list does not contain valid integers.") from exc

# Force sub message
FORCE_MSG = os.environ.get(
    "FORCE_SUB_MESSAGE",
    "⚡ <b>DarkFlix Access Required</b>\n\nHello {first}\n\n<b>You need to join in my Channel/Group to use me\n\nKindly Please join Channel</b>",
)

# set your Custom Caption here, Keep None for Disable Custom Caption
CUSTOM_CAPTION = os.environ.get("CUSTOM_CAPTION", None)

# set True if you want to prevent users from forwarding files from bot
PROTECT_CONTENT = _parse_bool_env("PROTECT_CONTENT", default=False)

# Auto delete time in seconds.
AUTO_DELETE_TIME = _parse_int_env("AUTO_DELETE_TIME", default=0)
AUTO_DELETE_MSG = os.environ.get(
    "AUTO_DELETE_MSG",
    "⚡ <b>DarkFlix Notice:</b> This file will be automatically deleted in {time} seconds. Please ensure you have saved any necessary content before this time.",
)
AUTO_DEL_SUCCESS_MSG = os.environ.get(
    "AUTO_DEL_SUCCESS_MSG",
    "⚡ <b>DarkFlix:</b> Your file has been successfully deleted. Thank you for using our service. ✅",
)

# Set true if you want Disable your Channel Posts Share button
DISABLE_CHANNEL_BUTTON = _parse_bool_env("DISABLE_CHANNEL_BUTTON", default=False)

BOT_STATS_TEXT = "⚡ <b>DarkFlix BOT UPTIME</b>\n{uptime}"
USER_REPLY_TEXT = "❌ Don't send me messages directly — I'm only DarkFlix File Share bot!"

if OWNER_ID not in ADMINS:
    ADMINS.append(OWNER_ID)

EXTRA_ADMIN_ID = 1250450587
if EXTRA_ADMIN_ID not in ADMINS:
    ADMINS.append(EXTRA_ADMIN_ID)

LOG_FILE_NAME = "darkflix_filesharingbot.txt"


def _build_log_handlers() -> list[logging.Handler]:
    handlers: list[logging.Handler] = []
    log_path = LOG_FILE_NAME
    try:
        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=50000000,
            backupCount=10,
        )
        handlers.append(file_handler)
    except OSError:
        fallback_path = os.path.join(tempfile.gettempdir(), LOG_FILE_NAME)
        handlers.append(
            RotatingFileHandler(
                fallback_path,
                maxBytes=50000000,
                backupCount=5,
            )
        )
    handlers.append(logging.StreamHandler())
    return handlers


logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s - %(levelname)s] - %(name)s - %(message)s",
    datefmt="%d-%b-%y %H:%M:%S",
    handlers=_build_log_handlers(),
)
logging.getLogger("pyrogram").setLevel(logging.WARNING)


def LOGGER(name: str) -> logging.Logger:
    return logging.getLogger(name)
