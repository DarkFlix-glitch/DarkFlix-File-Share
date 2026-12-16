
# (©) Shiva Tiwari | DARKFLIX
# Backup: @allhty4ku
# Owner: @DarkVIPown

import asyncio
import logging
from urllib.parse import quote

from pyrogram import filters, Client
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import FloodWait

from bot import Bot
from config import (
    ADMINS,
    CHANNEL_ID,
    DISABLE_CHANNEL_BUTTON,
    BRAND_OWNER,
    OWNER_HANDLE,
)
from helper_func import encode
from database.database import is_sudo

logger = logging.getLogger(__name__)


# ----------------------------------------------------------------------
# Dynamic Filters
# ----------------------------------------------------------------------
async def _admin_check(_, __, message: Message) -> bool:
    """Owner/ADMINS and database Sudo users are allowed."""

    user = message.from_user

    if not user:
        return False

    if user.id in ADMINS:
        return True

    try:
        return await is_sudo(user.id)
    except Exception:
        logger.exception("DarkFlix admin verification failed.")
        return False


async def _not_command(_, __, message: Message) -> bool:
    """Commands in text or media captions must not be copied."""

    text = message.text or message.caption or ""
    return not text.lstrip().startswith("/")


admin_filter = filters.create(_admin_check)
not_command = filters.create(_not_command)


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
async def _build_post_link_and_markup(
    client: Client,
    msg_id: int
) -> tuple[str, InlineKeyboardMarkup]:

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

    if not username:
        raise ValueError("DarkFlix bot username is not configured.")

    link = f"https://t.me/{username}?start={base64_string}"

    share_url = (
        "https://telegram.me/share/url?url="
        + quote(link, safe="")
    )

    reply_markup = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "🔁 Share URL",
                    url=share_url
                )
            ]
        ]
    )

    return link, reply_markup


async def _apply_reply_markup_safely(
    target_message: Message,
    reply_markup: InlineKeyboardMarkup
) -> None:

    try:
        await target_message.edit_reply_markup(reply_markup)

    except FloodWait as e:
        wait_time = getattr(e, "value", None) or getattr(e, "x", 5)
        await asyncio.sleep(wait_time)

        try:
            await target_message.edit_reply_markup(reply_markup)

        except Exception:
            logger.exception(
                "DarkFlix reply markup retry failed."
            )

    except Exception:
        logger.exception(
            "DarkFlix reply markup update failed."
        )


# ----------------------------------------------------------------------
# Admin/Sudo sends a file privately
# Save it to DB channel and generate link
# ----------------------------------------------------------------------
@Bot.on_message(filters.private & admin_filter & not_command)
async def channel_post(client: Client, message: Message):

    reply_text = await message.reply_text(
        "⏳ <b>Processing your file...</b>",
        quote=True
    )

    db_channel = getattr(client, "db_channel", None)
    target_chat_id = db_channel.id if db_channel else CHANNEL_ID

    try:
        try:
            post_message = await message.copy(
                chat_id=target_chat_id,
                disable_notification=True
            )

        except FloodWait as e:
            wait_time = getattr(e, "value", None) or getattr(e, "x", 5)
            await asyncio.sleep(wait_time)

            post_message = await message.copy(
                chat_id=target_chat_id,
                disable_notification=True
            )

        if not post_message:
            raise RuntimeError("File could not be saved.")

    except Exception:
        logger.exception("DarkFlix channel file upload failed.")

        await reply_text.edit_text(
            "❌ <b>File Upload Failed!</b>\n\n"
            "Please check the database channel permissions "
            "and try again."
        )
        return

    try:
        link, reply_markup = await _build_post_link_and_markup(
            client,
            post_message.id
        )

        await reply_text.edit_text(
            "✅ <b>DarkFlix Link Generated Successfully!</b>\n\n"
            f"🔗 <code>{link}</code>\n\n"
            f"<i>⚡ DARKFLIX • Managed by "
            f"{BRAND_OWNER} ({OWNER_HANDLE})</i>",
            reply_markup=reply_markup,
            disable_web_page_preview=True
        )

        if not DISABLE_CHANNEL_BUTTON:
            await _apply_reply_markup_safely(
                post_message,
                reply_markup
            )

    except Exception:
        logger.exception("DarkFlix link generation failed.")

        await reply_text.edit_text(
            "⚠️ <b>File Saved Successfully!</b>\n\n"
            "But link generation failed. "
            "Please check the bot logs."
        )


# ----------------------------------------------------------------------
# New DB channel post -> Add Share button
# ----------------------------------------------------------------------
@Bot.on_message(
    filters.channel
    & filters.incoming
    & filters.chat(CHANNEL_ID)
)
async def new_post(client: Client, message: Message):

    if DISABLE_CHANNEL_BUTTON:
        return

    try:
        _, reply_markup = await _build_post_link_and_markup(
            client,
            message.id
        )

        await _apply_reply_markup_safely(
            message,
            reply_markup
        )

    except Exception:
        logger.exception(
            "DarkFlix new channel post processing failed."
        )
