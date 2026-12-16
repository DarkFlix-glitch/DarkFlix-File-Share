# (©)Shiva Tiwari | DarkFlix (Backup: @allht4ku)

import asyncio
import logging
from urllib.parse import quote
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from bot import Bot
from config import ADMINS, CHANNEL_ID
from helper_func import encode, get_message_id

logger = logging.getLogger(__name__)
BACKUP_CHANNEL = "@allht4ku"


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


@Bot.on_message(filters.private & filters.user(ADMINS) & filters.command("batch"))
async def batch(client: Client, message: Message):
    if not message.from_user:
        return
    user_id = message.from_user.id

    while True:
        try:
            first_message = await client.ask(
                text="Forward the First Message from DB Channel (with Quotes)..\n\nor Send the DB Channel Post Link",
                chat_id=user_id,
                filters=(filters.forwarded | (filters.text & ~filters.forwarded)),
                timeout=60,
            )
        except asyncio.TimeoutError:
            await message.reply_text("⏳ Time out! Please run /batch again.", quote=True)
            return
        except Exception as e:
            logger.warning(f"DarkFlix batch first_message ask error ({BACKUP_CHANNEL}): {e}")
            return

        f_msg_id = await get_message_id(client, first_message)
        if f_msg_id:
            break
        else:
            await first_message.reply(
                "❌ Error\n\nthis Forwarded Post is not from my DB Channel or this Link is not taken from DB Channel",
                quote=True,
            )
            continue

    while True:
        try:
            second_message = await client.ask(
                text="Forward the Last Message from DB Channel (with Quotes)..\nor Send the DB Channel Post link",
                chat_id=user_id,
                filters=(filters.forwarded | (filters.text & ~filters.forwarded)),
                timeout=60,
            )
        except asyncio.TimeoutError:
            await message.reply_text("⏳ Time out! Please run /batch again.", quote=True)
            return
        except Exception as e:
            logger.warning(f"DarkFlix batch second_message ask error ({BACKUP_CHANNEL}): {e}")
            return

        s_msg_id = await get_message_id(client, second_message)
        if s_msg_id:
            break
        else:
            await second_message.reply(
                "❌ Error\n\nthis Forwarded Post is not from my DB Channel or this Link is not taken from DB Channel",
                quote=True,
            )
            continue

    db_chat_id = _get_db_chat_id(client)
    string = f"get-{f_msg_id * abs(db_chat_id)}-{s_msg_id * abs(db_chat_id)}"
    link, reply_markup = await _build_generated_link_and_markup(client, string)
    await second_message.reply_text(
        f"<b>Here is your link</b>\n\n{link}\n\n<i>⚡ DarkFlix ({BACKUP_CHANNEL}) • Shiva Tiwari (@DarkVIPown)</i>",
        quote=True,
        reply_markup=reply_markup,
    )


@Bot.on_message(filters.private & filters.user(ADMINS) & filters.command("genlink"))
async def link_generator(client: Client, message: Message):
    if not message.from_user:
        return
    user_id = message.from_user.id

    while True:
        try:
            channel_message = await client.ask(
                text="Forward Message from the DB Channel (with Quotes)..\nor Send the DB Channel Post link",
                chat_id=user_id,
                filters=(filters.forwarded | (filters.text & ~filters.forwarded)),
                timeout=60,
            )
        except asyncio.TimeoutError:
            await message.reply_text("⏳ Time out! Please run /genlink again.", quote=True)
            return
        except Exception as e:
            logger.warning(f"DarkFlix genlink ask error ({BACKUP_CHANNEL}): {e}")
            return

        msg_id = await get_message_id(client, channel_message)
        if msg_id:
            break
        else:
            await channel_message.reply(
                "❌ Error\n\nthis Forwarded Post is not from my DB Channel or this Link is not taken from DB Channel",
                quote=True,
            )
            continue

    db_chat_id = _get_db_chat_id(client)
    link, reply_markup = await _build_generated_link_and_markup(client, f"get-{msg_id * abs(db_chat_id)}")
    await channel_message.reply_text(
        f"<b>Here is your link</b>\n\n{link}\n\n<i>⚡ DarkFlix ({BACKUP_CHANNEL}) • Shiva Tiwari (@DarkVIPown)</i>",
        quote=True,
        reply_markup=reply_markup,
    )
