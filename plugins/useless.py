# (©) Shiva Tiwari | DarkFlix (Backup: @allhty4ku | Owner: @DarkVIPown)
# Sirf /stats (staff only). Bot user ke random messages par kabhi reply nahi karta.

import logging
from datetime import datetime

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


async def _staff(_, __, message: Message) -> bool:
    user = message.from_user
    return bool(user) and (user.id in ADMINS or await is_sudo(user.id))


staff_filter = filters.create(_staff, name="DarkFlixStatsStaff")


def _link(handle: str) -> str:
    return f"https://t.me/{handle.lstrip('@')}"


@Bot.on_message(filters.private & staff_filter & filters.command("stats"))
async def stats(bot: Bot, message: Message):
    uptime_start = getattr(bot, "uptime", None)
    total_seconds = max(0, int((datetime.now() - uptime_start).total_seconds())) if uptime_start else 0
    time = get_readable_time(total_seconds)

    try:
        text = BOT_STATS_TEXT.format(uptime=time)
    except Exception:
        text = f"<b>⚡ DarkFlix BOT UPTIME</b>\n<code>{time}</code>"

    await message.reply(
        (
            f"{text}\n\n"
            f"<b>👑 Owner:</b> {BRAND_OWNER} (<a href=\"{_link(OWNER_HANDLE)}\">{OWNER_HANDLE}</a>)\n"
            f"<b>📢 Backup:</b> <a href=\"{_link(BACKUP_CHANNEL)}\">{BACKUP_CHANNEL}</a> • "
            f"<b>🤖 Support:</b> <a href=\"{_link(SUPPORT_BOT)}\">{SUPPORT_BOT}</a>"
        ),
        quote=False,
        disable_web_page_preview=True,
    )

    # Command auto delete
    try:
        await message.delete()
    except Exception:
        pass
