
# (©) Shiva Tiwari | DARKFLIX
# Backup: @allhty4ku
# Owner: @DarkVIPown

import asyncio
import logging
from urllib.parse import quote

from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton

from bot import Bot
from config import (
    ADMINS,
    CHANNEL_ID,
    BACKUP_CHANNEL,
    OWNER_HANDLE,
    BRAND_OWNER,
)
from helper_func import encode, get_message_id
from database.database import is_sudo

logger = logging.getLogger(__name__)


# ----------------------------------------------------------------------
# Dynamic Admin Filter (Owner + ADMINS + DB Sudo)
# ----------------------------------------------------------------------
async def _admin_check(_, __, message: Message) -> bool:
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


admin_filter = filters.create(_admin_check)


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
async def _build_generated_link_and_markup(
    client: Client,
    payload: str
) -> tuple[str, InlineKeyboardMarkup]:

    base64_string = await encode(payload)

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


def _get_db_chat_id(client: Client) -> int:
    db_channel = getattr(client, "db_channel", None)
    return int(db_channel.id if db_channel else CHANNEL_ID)


def _result_text(link: str) -> str:
    return (
        "✅ <b>DARKFLIX LINK GENERATED SUCCESSFULLY!</b>\n\n"
        f"🔗 <code>{link}</code>\n\n"
        f"<i>⚡ DARKFLIX • Backup: {BACKUP_CHANNEL}\n"
        f"Managed by {BRAND_OWNER} ({OWNER_HANDLE})</i>"
    )


# ----------------------------------------------------------------------
# Ask DB Channel Message
# ----------------------------------------------------------------------
async def _ask_db_message(
    client: Client,
    user_id: int,
    prompt: str,
    cmd: str
):
    """
    DB channel ka forwarded message ya post link maango.

    Return:
        (msg_id, last_user_message)
        (None, None) on timeout/cancel.
    """

    while True:
        try:
            answer = await client.ask(
                text=prompt,
                chat_id=user_id,
                filters=(
                    filters.forwarded
                    | (filters.text & ~filters.forwarded)
                ),
                timeout=60,
            )

        except asyncio.TimeoutError:
            await client.send_message(
                user_id,
                f"⏳ <b>Time out!</b>\n\n"
                f"Please run /{cmd} again."
            )
            return None, None

        except Exception as e:
            if "Timeout" in type(e).__name__:
                await client.send_message(
                    user_id,
                    f"⏳ <b>Time out!</b>\n\n"
                    f"Please run /{cmd} again."
                )
            else:
                logger.exception(
                    f"DarkFlix {cmd} ask failed: {e}"
                )

                await client.send_message(
                    user_id,
                    "❌ <b>Something went wrong.</b>\n"
                    "Please try the command again."
                )

            return None, None

        # Command received -> cancel current process
        if answer.text and answer.text.lstrip().startswith("/"):
            await answer.reply_text(
                "🚫 <b>Process Cancelled!</b>",
                quote=True
            )
            return None, None

        try:
            msg_id = await get_message_id(client, answer)

        except Exception:
            logger.exception(
                f"DarkFlix {cmd} message ID extraction failed."
            )
            msg_id = None

        if msg_id:
            return msg_id, answer

        await answer.reply_text(
            "❌ <b>Invalid Message or Link!</b>\n\n"
            "Please send a forwarded post from the DarkFlix DB Channel "
            "or a valid post link from that channel.\n\n"
            "<i>Try again or send /cancel to stop.</i>",
            quote=True,
        )


# ----------------------------------------------------------------------
# /batch
# ----------------------------------------------------------------------
@Bot.on_message(
    filters.private & admin_filter & filters.command("batch")
)
async def batch(client: Client, message: Message):

    if not message.from_user:
        return

    user_id = message.from_user.id

    f_msg_id, _ = await _ask_db_message(
        client,
        user_id,
        "📥 <b>Send the FIRST message from DB Channel.</b>\n\n"
        "<i>Forward the post with quotes or send its post link.</i>",
        "batch",
    )

    if not f_msg_id:
        return

    s_msg_id, second_message = await _ask_db_message(
        client,
        user_id,
        "📤 <b>Send the LAST message from DB Channel.</b>\n\n"
        "<i>Forward the post with quotes or send its post link.</i>",
        "batch",
    )

    if not s_msg_id:
        return

    if s_msg_id < f_msg_id:
        await second_message.reply_text(
            "❌ <b>Invalid Batch Range!</b>\n\n"
            "The last message ID must be greater than "
            "or equal to the first message ID.",
            quote=True,
        )
        return

    try:
        db_chat_id = abs(_get_db_chat_id(client))

        payload = (
            f"get-{f_msg_id * db_chat_id}-"
            f"{s_msg_id * db_chat_id}"
        )

        link, reply_markup = await _build_generated_link_and_markup(
            client,
            payload
        )

        await second_message.reply_text(
            _result_text(link),
            quote=True,
            reply_markup=reply_markup,
            disable_web_page_preview=True,
        )

    except Exception:
        logger.exception("DarkFlix batch link generation failed.")

        await client.send_message(
            user_id,
            "❌ <b>Batch Link Generation Failed!</b>\n\n"
            "Please check the bot logs and try again."
        )


# ----------------------------------------------------------------------
# /genlink
# ----------------------------------------------------------------------
@Bot.on_message(
    filters.private & admin_filter & filters.command("genlink")
)
async def link_generator(client: Client, message: Message):

    if not message.from_user:
        return

    user_id = message.from_user.id

    msg_id, channel_message = await _ask_db_message(
        client,
        user_id,
        "🔗 <b>Forward a message from DB Channel.</b>\n\n"
        "<i>Forward the post with quotes or send its post link.</i>",
        "genlink",
    )

    if not msg_id:
        return

    try:
        db_chat_id = abs(_get_db_chat_id(client))

        payload = f"get-{msg_id * db_chat_id}"

        link, reply_markup = await _build_generated_link_and_markup(
            client,
            payload
        )

        await channel_message.reply_text(
            _result_text(link),
            quote=True,
            reply_markup=reply_markup,
            disable_web_page_preview=True,
        )

    except Exception:
        logger.exception("DarkFlix genlink generation failed.")

        await client.send_message(
            user_id,
            "❌ <b>Link Generation Failed!</b>\n\n"
            "Please check the bot logs and try again."
        )
