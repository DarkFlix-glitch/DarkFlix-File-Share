# (©)Shiva Tiwari | DarkFlix

import asyncio
import logging
from urllib.parse import quote
from pyrogram import filters, Client
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import FloodWait

from bot import Bot
from config import ADMINS, CHANNEL_ID, DISABLE_CHANNEL_BUTTON
from helper_func import encode

logger = logging.getLogger(__name__)


async def _build_post_link_and_markup(client: Client, msg_id: int) -> tuple[str, InlineKeyboardMarkup]:
    db_channel = getattr(client, "db_channel", None)
    db_chat_id = db_channel.id if db_channel else CHANNEL_ID
    converted_id = msg_id * abs(int(db_chat_id))
    string = f"get-{converted_id}"
    base64_string = await encode(string)

    username = getattr(client, "username", None)
    if not username:
        me = await client.get_me()
        username = me.username
        client.username = username

    link = f"https://t.me/{username}?start={base64_string}"
    share_url = f"https://telegram.me/share/url?url={quote(link, safe='')}"
    reply_markup = InlineKeyboardMarkup(
        [[InlineKeyboardButton("🔁 Share URL", url=share_url)]]
    )
    return link, reply_markup


async def _apply_reply_markup_safely(target_message: Message, reply_markup: InlineKeyboardMarkup) -> None:
    try:
        await target_message.edit_reply_markup(reply_markup)
    except FloodWait as e:
        wait_time = getattr(e, "value", None) or getattr(e, "x", 5)
        await asyncio.sleep(wait_time)
        try:
            await target_message.edit_reply_markup(reply_markup)
        except Exception as retry_err:
            logger.warning(f"DarkFlix reply markup retry failed: {retry_err}")
    except Exception as err:
        logger.warning(f"DarkFlix reply markup update skipped/failed: {err}")


@Bot.on_message(
    filters.private
    & filters.user(ADMINS)
    & ~filters.command(["start", "users", "broadcast", "batch", "genlink", "stats"])
)
async def channel_post(client: Client, message: Message):
    reply_text = await message.reply_text("Please Wait...!", quote=True)
    db_channel = getattr(client, "db_channel", None)
    target_chat_id = db_channel.id if db_channel else CHANNEL_ID

    try:
        post_message = await message.copy(chat_id=target_chat_id, disable_notification=True)
    except FloodWait as e:
        wait_time = getattr(e, "value", None) or getattr(e, "x", 5)
        await asyncio.sleep(wait_time)
        try:
            post_message = await message.copy(chat_id=target_chat_id, disable_notification=True)
        except Exception as retry_err:
            logger.error(f"DarkFlix channel_post retry failed: {retry_err}")
            await reply_text.edit_text("Something went Wrong..!")
            return
    except Exception as e:
        logger.error(f"DarkFlix channel_post error: {e}")
        await reply_text.edit_text("Something went Wrong..!")
        return

    if not post_message:
        await reply_text.edit_text("Something went Wrong..!")
        return

    link, reply_markup = await _build_post_link_and_markup(client, post_message.id)

    await reply_text.edit(
        f"<b>Here is your link</b>\n\n{link}\n\n<i>⚡ DarkFlix • Managed by Shiva Tiwari (@DarkVIPown)</i>",
        reply_markup=reply_markup,
        disable_web_page_preview=True,
    )

    if not DISABLE_CHANNEL_BUTTON:
        await _apply_reply_markup_safely(post_message, reply_markup)


@Bot.on_message(filters.channel & filters.incoming & filters.chat(CHANNEL_ID))
async def new_post(client: Client, message: Message):
    if DISABLE_CHANNEL_BUTTON:
        return

    _, reply_markup = await _build_post_link_and_markup(client, message.id)
    await _apply_reply_markup_safely(message, reply_markup)
