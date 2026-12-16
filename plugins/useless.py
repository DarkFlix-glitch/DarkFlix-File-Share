# (©)Shiva Tiwari | DarkFlix (Backup: @allhty4ku | Owner: @DarkVIPown)

import logging
from bot import Bot
from pyrogram.types import Message
from pyrogram import filters
from config import ADMINS, BOT_STATS_TEXT, USER_REPLY_TEXT
from datetime import datetime
from helper_func import get_readable_time

logger = logging.getLogger(__name__)

# =====================================================================================##
# DARKFLIX BRANDING CONFIGURATION (Shiva Tiwari)
# =====================================================================================##
BRAND_OWNER = "Shiva Tiwari"
BACKUP_CHANNEL = "@allhty4ku"
OWNER_HANDLE = "@DarkVIPown"
SUPPORT_BOT = "@Seeai_bbot"
PAYMENT_HUB = "@allpaymenthub24h"
MOVIE_BOT = "@Movdx_bot"
MOVIE_GROUP_URL = "https://t.me/+X5WG9KxYY6xjMGY1"

DEFAULT_PM_FALLBACK = (
    "<b>🎬 DarkFlix Official Desk</b>\n"
    "<i>Direct PM mein movie search disabled hai. Movies/series ke liye hamara "
    '<a href="https://t.me/+X5WG9KxYY6xjMGY1"><b>Movie Search Group</b></a> join karein, '
    "ya help/orders ke liye <b>@DarkVIPown</b> / <b>@Seeai_bbot</b> se sampark karein.</i>\n\n"
    "⚠️ <i>Strict Zero Refund Policy applies on all digital orders.</i>"
)
# =====================================================================================##


@Bot.on_message(filters.command("stats") & filters.user(ADMINS))
async def stats(bot: Bot, message: Message):
    now = datetime.now()
    uptime_start = getattr(bot, "uptime", None)
    if uptime_start:
        delta = now - uptime_start
        total_seconds = max(0, int(delta.total_seconds()))
    else:
        total_seconds = 0

    time = get_readable_time(total_seconds)
    try:
        text = BOT_STATS_TEXT.format(uptime=time)
    except Exception:
        text = f"<b>⚡ DarkFlix BOT UPTIME</b>\n<code>{time}</code>"

    await message.reply(
        (
            f"{text}\n\n"
            f"<b>👑 Owner:</b> {BRAND_OWNER} (<a href=\"https://t.me/DarkVIPown\">{OWNER_HANDLE}</a>)\n"
            f"<b>📢 Backup:</b> <a href=\"https://t.me/allhty4ku\">{BACKUP_CHANNEL}</a> • "
            f"<b>🤖 Support:</b> <a href=\"https://t.me/Seeai_bbot\">{SUPPORT_BOT}</a>"
        ),
        quote=True,
        disable_web_page_preview=True,
    )


@Bot.on_message(filters.private & filters.incoming)
async def useless(_, message: Message):
    active_reply = USER_REPLY_TEXT if USER_REPLY_TEXT else DEFAULT_PM_FALLBACK
    try:
        await message.reply(
            (
                f"{active_reply}\n\n"
                f"<i>⚡ DarkFlix ({BRAND_OWNER}) • "
                f"<a href=\"https://t.me/allhty4ku\">{BACKUP_CHANNEL}</a> • "
                f"<a href=\"https://t.me/DarkVIPown\">{OWNER_HANDLE}</a></i>"
            ),
            quote=True,
            disable_web_page_preview=True,
        )
    except Exception as e:
        logger.warning(f"DarkFlix useless reply warning ({BRAND_OWNER} | {BACKUP_CHANNEL}): {e}")
