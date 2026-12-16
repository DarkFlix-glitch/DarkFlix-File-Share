
# (©) Shiva Tiwari | DARKFLIX
# Backup: @allhty4ku
# Owner: @DarkVIPown
# Only /stats command | Staff only
# No replies to random user messages

import logging
from datetime import datetime, timezone

from pyrogram import filters
from pyrogram.types import Message

from bot import Bot
from config import (
    ADMINS,
    BOT_STATS_TEXT,
    BRAND_OWNER,
    BACKUP_CHANNEL,
    OWNER_HANDLE,
    SUPPORT_BOT,
)
from database.database import is_sudo
from helper_func import get_readable_time

logger = logging.getLogger(__name__)


# ----------------------------------------------------------------------
# Staff Filter (Owner + ADMINS + Database Sudo)
# ----------------------------------------------------------------------
async def _staff(_, __, message: Message) -> bool:
    user = message.from_user

    if not user:
        return False

    if user.id in ADMINS:
        return True

    try:
        return await is_sudo(user.id)
    except Exception:
        logger.exception("DarkFlix stats staff verification failed.")
        return False


staff_filter = filters.create(
    _staff,
    name="DarkFlixStatsStaff"
)


# ----------------------------------------------------------------------
# Telegram Link Helper
# ----------------------------------------------------------------------
def _link(handle: str) -> str:
    return f"https://t.me/{handle.lstrip('@')}"


# ----------------------------------------------------------------------
# Uptime Helper
# ----------------------------------------------------------------------
def _get_uptime(bot: Bot) -> str:
    uptime_start = getattr(bot, "uptime", None)

    if not uptime_start:
        return get_readable_time(0)

    try:
        now = datetime.now(timezone.utc)

        if uptime_start.tzinfo is None:
            uptime_start = uptime_start.replace(tzinfo=timezone.utc)
        else:
            uptime_start = uptime_start.astimezone(timezone.utc)

        total_seconds = max(
            0,
            int((now - uptime_start).total_seconds())
        )

        return get_readable_time(total_seconds)

    except Exception:
        logger.exception("DarkFlix uptime calculation failed.")
        return get_readable_time(0)


# ----------------------------------------------------------------------
# /stats (Staff Only)
# ----------------------------------------------------------------------
@Bot.on_message(
    filters.private
    & staff_filter
    & filters.command("stats")
)
async def stats(bot: Bot, message: Message):

    time = _get_uptime(bot)

    try:
        text = BOT_STATS_TEXT.format(
            uptime=time
        )

    except Exception:
        logger.exception("DarkFlix BOT_STATS_TEXT formatting failed.")

        text = (
            "<b>⚡ DARKFLIX BOT UPTIME</b>\n"
            f"<code>{time}</code>"
        )

    final_text = (
        f"{text}\n\n"
        f"<b>👑 Owner:</b> "
        f"{BRAND_OWNER} "
        f"(<a href=\"{_link(OWNER_HANDLE)}\">{OWNER_HANDLE}</a>)\n"
        f"<b>📢 Backup:</b> "
        f"<a href=\"{_link(BACKUP_CHANNEL)}\">{BACKUP_CHANNEL}</a>\n"
        f"<b>🤖 Support:</b> "
        f"<a href=\"{_link(SUPPORT_BOT)}\">{SUPPORT_BOT}</a>"
    )

    try:
        await message.reply(
            final_text,
            quote=False,
            disable_web_page_preview=True,
        )

    except Exception:
        logger.exception("DarkFlix stats message sending failed.")
        return

    # Delete command after successful response
    try:
        await message.delete()
    except Exception:
        logger.warning("DarkFlix stats command deletion failed.")
