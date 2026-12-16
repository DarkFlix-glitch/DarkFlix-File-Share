
# (©) Shiva Tiwari | DarkFlix Edition
# Backup: @allhty4ku | Owner: @DarkVIPown

from __future__ import annotations

import os
import re
import logging
import tempfile

from dotenv import load_dotenv
from logging.handlers import RotatingFileHandler

load_dotenv()

# =====================================================================================##
# DARKFLIX BRANDING CONSTANTS (Shiva Tiwari)
# =====================================================================================##

BRAND_OWNER = "Shiva Tiwari"
BACKUP_CHANNEL = "@allhty4ku"
OWNER_HANDLE = "@DarkVIPown"
SUPPORT_BOT = "@Seeai_bbot"
PAYMENT_HUB = "@allpaymenthub24h"
MOVIE_BOT = "@Movdx_bot"
MOVIE_GROUP_URL = "https://t.me/+X5WG9KxYY6xjMGY1"

PAYMENT_MODES_TEXT = "UPI (India) & Global Crypto"

ZERO_REFUND_NOTICE = (
    "Strict Zero Refund Policy: All digital products, subscriptions, vouchers, "
    "game top-ups, VPS/hosting plans, and boosts are final once delivered."
)

# =====================================================================================##
# ENVIRONMENT HELPERS
# =====================================================================================##

def _get_env(key: str, default: str = "") -> str:
    val = os.environ.get(key)

    if val is None or str(val).strip() == "":
        return default

    return str(val).strip()


def _require_env(key: str) -> str:
    val = _get_env(key, "")

    if not val:
        raise ValueError(
            f"Missing required environment variable: {key}"
        )

    return val


def _parse_int_env(
    key: str,
    default: int | None = None,
    required: bool = False,
) -> int:

    raw = _get_env(key, "")

    if raw == "":
        if default is not None:
            return int(default)

        if required:
            raise ValueError(
                f"Missing required environment variable: {key}"
            )

        raise ValueError(
            f"Environment variable {key} must be an integer."
        )

    try:
        return int(raw)

    except (ValueError, TypeError) as exc:
        if default is not None:
            return int(default)

        raise ValueError(
            f"Environment variable {key} must be a valid integer, "
            f"got: {raw!r}"
        ) from exc


def _parse_bool_env(key: str, default: bool = False) -> bool:

    raw = _get_env(key, "").lower()

    if raw == "":
        return default

    if raw in ("true", "1", "yes", "on"):
        return True

    if raw in ("false", "0", "no", "off"):
        return False

    return default


# =====================================================================================##
# BOT CONFIGURATION
# =====================================================================================##

# Bot token @BotFather (DarkFlix - Shiva Tiwari)

TG_BOT_TOKEN = _require_env("9089813093:AAG2ATxqULq7bFBIyF5wil0jd7iEQRnpFhg")

# Telegram API ID

APP_ID = _parse_int_env(
    "APP_ID",
    default=38532278,
    required=True,
)

# Telegram API HASH

API_HASH = _require_env("cf66fdfde13c4ebec1473c3886441274")

# Database Channel ID

CHANNEL_ID = _parse_int_env(
    "CHANNEL_ID",
    default=-1006042392872,
    required=True,
)

# OWNER ID

OWNER_ID = _parse_int_env(
    "OWNER_ID",
    default=8252506922,
    required=True,
)

# =====================================================================================##
# SERVER CONFIGURATION
# =====================================================================================##

PORT = _get_env("PORT", "8080") or "8080"

try:
    _port_number = int(PORT)

    if not 1 <= _port_number <= 65535:
        raise ValueError

except ValueError as exc:
    raise ValueError(
        f"PORT must be between 1 and 65535, got: {PORT!r}"
    ) from exc


# =====================================================================================##
# DATABASE CONFIGURATION
# =====================================================================================##

DB_URI = _require_env("mongodb+srv://Vjvivivuvuv77123:darkflixai@cluster0.xlzf1fn.mongodb.net/?retryWrites=true&w=majority")

DB_NAME = (
    _get_env("DATABASE_NAME", "darkflix_filesharebot")
    or "darkflix_filesharebot"
)

# =====================================================================================##
# FORCE SUBSCRIPTION CONFIGURATION
# =====================================================================================##

FORCE_SUB_CHANNEL = _parse_int_env(
    "FORCE_SUB_CHANNEL",
    default=-1003911504299,
)

FORCE_SUB_CHANNEL_2 = _parse_int_env(
    "FORCE_SUB_CHANNEL_2",
    default=-1003288709422,
)

# Dono channels ki list (0 wale automatically skip honge)

FORCE_SUB_CHANNELS: list[int] = list(
    dict.fromkeys(
        c for c in (
            FORCE_SUB_CHANNEL,
            FORCE_SUB_CHANNEL_2,
        )
        if c
    )
)

_join_req_raw = _get_env("JOIN_REQUEST_ENABLED", "")

JOIN_REQUEST_ENABLE = (
    _parse_bool_env(
        "JOIN_REQUEST_ENABLED",
        default=False,
    )
    if _join_req_raw != ""
    else None
)

# =====================================================================================##
# WORKERS CONFIGURATION
# =====================================================================================##

TG_BOT_WORKERS = _parse_int_env(
    "TG_BOT_WORKERS",
    default=4,
)

if TG_BOT_WORKERS < 1:
    raise ValueError(
        "TG_BOT_WORKERS must be at least 1."
    )

# =====================================================================================##
# START MESSAGE CONFIGURATION
# =====================================================================================##

START_PIC = _get_env("START_PIC", "")

START_MSG = os.environ.get(
    "START_MESSAGE",
    (
        "⚡ <b>DarkFlix File Share</b>\n\n"
        "Hello {first}\n\n"
        "I can store private files in Specified Channel and other users can access it from special link.\n"
        "Movies & series ke liye hamara search group join karein: "
        '<a href="https://t.me/+X5WG9KxYY6xjMGY1"><b>Movie Group</b></a>\n\n'
        "<i>Managed by Shiva Tiwari (@DarkVIPown) • Backup: @allhty4ku</i>"
    ),
)

# =====================================================================================##
# ADMIN CONFIGURATION
# =====================================================================================##

# Only Owner is Admin

ADMINS: list[int] = [OWNER_ID]

# =====================================================================================##
# FORCE SUB MESSAGE
# =====================================================================================##

FORCE_MSG = os.environ.get(
    "FORCE_SUB_MESSAGE",
    (
        "⚡ <b>DarkFlix Access Required</b>\n\n"
        "Hello {first}\n\n"
        "<b>You need to join in my Channel/Group to use me</b>\n\n"
        "<i>DarkFlix • Shiva Tiwari (@DarkVIPown) • @allhty4ku</i>"
    ),
)

# =====================================================================================##
# CUSTOM CAPTION CONFIGURATION
# =====================================================================================##

CUSTOM_CAPTION = os.environ.get(
    "CUSTOM_CAPTION",
    None,
)

# =====================================================================================##
# CONTENT PROTECTION
# =====================================================================================##

PROTECT_CONTENT = _parse_bool_env(
    "PROTECT_CONTENT",
    default=False,
)

# =====================================================================================##
# AUTO DELETE CONFIGURATION
# =====================================================================================##

AUTO_DELETE_TIME = _parse_int_env(
    "AUTO_DELETE_TIME",
    default=0,
)

if AUTO_DELETE_TIME < 0:
    raise ValueError(
        "AUTO_DELETE_TIME cannot be negative."
    )

AUTO_DELETE_MSG = os.environ.get(
    "AUTO_DELETE_MSG",
    (
        "⚡ <b>DarkFlix Notice:</b> This file will be automatically deleted in {time} seconds. "
        "Please ensure you have saved any necessary content before this time.\n"
        "<i>Shiva Tiwari • @allhty4ku</i>"
    ),
)

AUTO_DEL_SUCCESS_MSG = os.environ.get(
    "AUTO_DEL_SUCCESS_MSG",
    (
        "⚡ <b>DarkFlix:</b> Your file has been successfully deleted. "
        "Thank you for using our service. ✅"
    ),
)

# =====================================================================================##
# CHANNEL BUTTON CONFIGURATION
# =====================================================================================##

DISABLE_CHANNEL_BUTTON = _parse_bool_env(
    "DISABLE_CHANNEL_BUTTON",
    default=False,
)

# =====================================================================================##
# BOT MESSAGES
# =====================================================================================##

BOT_STATS_TEXT = (
    "⚡ <b>DarkFlix BOT UPTIME</b>\n"
    "{uptime}\n"
    "<i>Shiva Tiwari • @allhty4ku</i>"
)

USER_REPLY_TEXT = (
    "❌ Don't send me messages directly — I'm only DarkFlix File Share bot!\n"
    '🎬 Movie Search: <a href="https://t.me/+X5WG9KxYY6xjMGY1"><b>Join Group</b></a> | '
    "👑 Owner: @DarkVIPown | 📢 Backup: @allhty4ku"
)

# =====================================================================================##
# LOGGING CONFIGURATION
# =====================================================================================##

LOG_FILE_NAME = "darkflix_filesharingbot.txt"


def _build_log_handlers() -> list[logging.Handler]:

    handlers: list[logging.Handler] = []

    try:
        file_handler = RotatingFileHandler(
            LOG_FILE_NAME,
            maxBytes=50000000,
            backupCount=10,
            encoding="utf-8",
        )

        handlers.append(file_handler)

    except OSError:

        fallback_path = os.path.join(
            tempfile.gettempdir(),
            LOG_FILE_NAME,
        )

        try:
            fallback_handler = RotatingFileHandler(
                fallback_path,
                maxBytes=50000000,
                backupCount=5,
                encoding="utf-8",
            )

            handlers.append(fallback_handler)

        except OSError:
            pass

    handlers.append(
        logging.StreamHandler()
    )

    return handlers


# =====================================================================================##
# LOGGER INITIALIZATION
# =====================================================================================##

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s - %(levelname)s] - %(name)s - %(message)s",
    datefmt="%d-%b-%y %H:%M:%S",
    handlers=_build_log_handlers(),
)

logging.getLogger("pyrogram").setLevel(
    logging.WARNING
)


def LOGGER(name: str) -> logging.Logger:
    return logging.getLogger(name)


# =====================================================================================##
# DARKFLIX CONFIGURATION LOADED
# =====================================================================================##
