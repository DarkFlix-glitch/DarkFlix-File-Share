# (©) Shiva Tiwari | DarkFlix (Backup: @allhty4ku | Owner: @DarkVIPown)

import asyncio
import logging
from urllib.parse import quote

from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton

from bot import Bot
from config import ADMINS, CHANNEL_ID, BACKUP_CHANNEL, OWNER_HANDLE, BRAND_OWNER
from helper_func import encode, get_message_id
from database.database import is_sudo

logger = logging.getLogger(__name__)


# ----------------------------------------------------------------------
# Dynamic admin filter (Owner + ADMINS + DB Sudo)
# ----------------------------------------------------------------------
async def _admin_check(_, __, message: Message) -> bool:
    user = message.from_user
    if not user:
        return False
    if user.id in ADMINS:
        return True
    return await is_sudo(user.id)


admin_filter = filters.create(_admin_check)


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
async def _build_generated_link_and_markup(client: Client, payload: str) -> tuple[str, InlineKeyboardMarkup]:
    base64_string = await encode(payload)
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


def _get_db_chat_id(client: Client) -> int:
    db_channel = getattr(client, "db_channel", None)
    return int(db_channel.id if db_channel else CHANNEL_ID)


def _result_text(link: str) -> str:
    return (
        "✅ <b>Link Generated Successfully</b>\n\n"
        f"🔗 <code>{link}</code>\n\n"
        f"<i>⚡ DarkFlix ({BACKUP_CHANNEL}) • {BRAND_OWNER} ({OWNER_HANDLE})</i>"
    )


async def _ask_db_message(client: Client, user_id: int, prompt: str, cmd: str):
    """
    DB channel ka message/link maango aur uska msg_id return karo.
    Return: (msg_id, last_user_message) ya (None, None) agar timeout/cancel.
    """
    while True:
        try:
            answer = await client.ask(
                text=prompt,
                chat_id=user_id,
                filters=(filters.forwarded | (filters.text & ~filters.forwarded)),
                timeout=60,
            )
        except Exception as e:
            if isinstance(e, asyncio.TimeoutError) or "Timeout" in type(e).__name__:
                await client.send_message(
                    user_id, f"⏳ <b>Time out!</b> Please run /{cmd} again."
                )
            else:
                logger.warning(f"DarkFlix {cmd} ask error: {e}")
            return None, None

        # User ne koi command bheja to process cancel
        if answer.text and answer.text.startswith("/"):
            await answer.reply_text("🚫 <b>Cancelled.</b>", quote=True)
            return None, None

        msg_id = await get_message_id(client, answer)
        if msg_id:
            return msg_id, answer

        await answer.reply(
            "❌ <b>Error</b>\n\n"
            "This forwarded post is not from my DB Channel, "
            "or this link is not taken from the DB Channel.\n\n"
            "<i>Dobara bhejo ya /cancel likho.</i>",
            quote=True,
        )


# ----------------------------------------------------------------------
# /batch
# ----------------------------------------------------------------------
@Bot.on_message(filters.private & admin_filter & filters.command("batch"))
async def batch(client: Client, message: Message):
    if not message.from_user:
        return
    user_id = message.from_user.id

    f_msg_id, _ = await _ask_db_message(
        client,
        user_id,
        "📥 <b>Forward the FIRST message from DB Channel (with quotes)</b>\n\n"
        "<i>ya DB Channel ka post link bhejo.</i>",
        "batch",
    )
    if not f_msg_id:
        return

    s_msg_id, second_message = await _ask_db_message(
        client,
        user_id,
        "📤 <b>Forward the LAST message from DB Channel (with quotes)</b>\n\n"
        "<i>ya DB Channel ka post link bhejo.</i>",
        "batch",
    )
    if not s_msg_id:
        return

    db_chat_id = abs(_get_db_chat_id(client))
    string = f"get-{f_msg_id * db_chat_id}-{s_msg_id * db_chat_id}"
    link, reply_markup = await _build_generated_link_and_markup(client, string)
    await second_message.reply_text(
        _result_text(link),
        quote=True,
        reply_markup=reply_markup,
        disable_web_page_preview=True,
    )


# ----------------------------------------------------------------------
# /genlink
# ----------------------------------------------------------------------
@Bot.on_message(filters.private & admin_filter & filters.command("genlink"))
async def link_generator(client: Client, message: Message):
    if not message.from_user:
        return
    user_id = message.from_user.id

    msg_id, channel_message = await _ask_db_message(
        client,
        user_id,
        "🔗 <b>Forward a message from DB Channel (with quotes)</b>\n\n"
        "<i>ya DB Channel ka post link bhejo.</i>",
        "genlink",
    )
    if not msg_id:
        return

    db_chat_id = abs(_get_db_chat_id(client))
    link, reply_markup = await _build_generated_link_and_markup(client, f"get-{msg_id * db_chat_id}")
    await channel_message.reply_text(
        _result_text(link),
        quote=True,
        reply_markup=reply_markup,
        disable_web_page_preview=True,
    )
