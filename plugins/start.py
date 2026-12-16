# (©)Shiva Tiwari | DarkFlix (Backup: @allhty4ku | Owner: @DarkVIPown)

import os
import asyncio
import logging
from pyrogram import Client, filters
from pyrogram.enums import ParseMode
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated

from bot import Bot
from config import (
    ADMINS,
    FORCE_MSG,
    START_MSG,
    CUSTOM_CAPTION,
    DISABLE_CHANNEL_BUTTON,
    PROTECT_CONTENT,
    START_PIC,
    AUTO_DELETE_TIME,
    AUTO_DELETE_MSG,
    JOIN_REQUEST_ENABLE,
    FORCE_SUB_CHANNEL,
    CHANNEL_ID,
)
from helper_func import subscribed, decode, get_messages, delete_file
from database.database import add_user, del_user, full_userbase, present_user

logger = logging.getLogger(__name__)

# =====================================================================================##
# DARKFLIX BRANDING & WELCOME CONFIGURATION (Shiva Tiwari)
# =====================================================================================##
BRAND_OWNER = "Shiva Tiwari"
BACKUP_CHANNEL = "@allhty4ku"
OWNER_HANDLE = "@DarkVIPown"
SUPPORT_BOT = "@Seeai_bbot"
PAYMENT_HUB = "@allpaymenthub24h"
MOVIE_BOT = "@Movdx_bot"
MOVIE_GROUP_URL = "https://t.me/+X5WG9KxYY6xjMGY1"

DARKFLIX_WELCOME_FALLBACK = """<b>♛ <a href="https://t.me/allhty4ku">𝐃𝐀𝐑𝐊𝐅𝐋𝐈𝐗 • 𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐃𝐄𝐒𝐊</a> ♛</b>
⚡ <i>Powered by Shiva Tiwari • Verified DarkFlix Network</i>

<blockquote><i>Swagat hai {mention}!
Yahan aapko fast delivery, verified links aur official updates milte hain.
Movies & series ke liye hamare search group se judein, aur orders/support ke liye official handles use karein.</i></blockquote>

🟢 <b>𝐔𝐒𝐄𝐑 𝐃𝐄𝐓𝐀𝐈𝐋𝐒</b>
• 👤 <b>Name:</b> {mention}
• 🏷️ <b>Username:</b> <code>{username}</code>
• 🆔 <b>User ID:</b> <code>{id}</code>

🟣 <b>𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐍𝐄𝐓𝐖𝐎𝐑𝐊</b>
• 📢 <b>Main Backup:</b> <a href="https://t.me/allhty4ku"><b>@allhty4ku</b></a>
• 🎬 <b>Movie Group:</b> <a href="https://t.me/+X5WG9KxYY6xjMGY1"><b>Join Search Group</b></a>
• 🤖 <b>Movie Bot:</b> <a href="https://t.me/Movdx_bot"><b>@Movdx_bot</b></a>
• 💬 <b>Support Bot:</b> <a href="https://t.me/Seeai_bbot"><b>@Seeai_bbot</b></a>
• 💳 <b>Payment Proofs:</b> <a href="https://t.me/allpaymenthub24h"><b>@allpaymenthub24h</b></a>
• 👑 <b>Owner:</b> <a href="https://t.me/DarkVIPown"><b>@DarkVIPown</b></a>

⚠️ <b>Strict Zero Refund Policy:</b> All delivered files, subscriptions, and digital orders are final.

<tg-spoiler><b><i>✦･ﾟ: 👑 <a href="https://t.me/DarkVIPown">@DarkVIPown</a> • 𝐃𝐀𝐑𝐊𝐅𝐋𝐈𝐗 ({BRAND_OWNER}) 👑 :･ﾟ✦</i></b></tg-spoiler>"""
# =====================================================================================##


def _get_db_channel_abs_id(client: Client) -> int:
    db_channel = getattr(client, "db_channel", None)
    raw_id = db_channel.id if db_channel else CHANNEL_ID
    return abs(int(raw_id))


def _format_user_template(template: str, user) -> str:
    if not user:
        return template
    data = {
        "first": user.first_name or "",
        "last": user.last_name or "",
        "username": None if not user.username else "@" + user.username,
        "mention": user.mention,
        "id": user.id,
    }
    try:
        return template.format(**data)
    except Exception:
        return template


@Bot.on_message(filters.command("start") & filters.private & subscribed)
async def start_command(client: Client, message: Message):
    if not message.from_user:
        return
    user = message.from_user
    user_id = user.id

    try:
        if not await present_user(user_id):
            await add_user(user_id)
    except Exception as e:
        logger.warning(f"DarkFlix user register warning ({BACKUP_CHANNEL} | {BRAND_OWNER}): {e}")

    text = message.text or ""
    if len(text) > 7:
        try:
            base64_string = text.split(" ", 1)[1].strip()
        except Exception:
            return

        if not base64_string:
            return

        try:
            string = await decode(base64_string)
            argument = string.split("-")
        except Exception as e:
            logger.warning(f"DarkFlix invalid payload decode ({BRAND_OWNER}): {e}")
            await message.reply_text("❌ Invalid or corrupted link.", quote=True)
            return

        db_abs_id = _get_db_channel_abs_id(client)
        ids = []

        if len(argument) == 3:
            try:
                start = int(int(argument[1]) / db_abs_id)
                end = int(int(argument[2]) / db_abs_id)
            except Exception:
                await message.reply_text("❌ Invalid batch link parameters.", quote=True)
                return

            if start <= end:
                ids = list(range(start, end + 1))
            else:
                ids = []
                i = start
                while True:
                    ids.append(i)
                    i -= 1
                    if i < end:
                        break
        elif len(argument) == 2:
            try:
                ids = [int(int(argument[1]) / db_abs_id)]
            except Exception:
                await message.reply_text("❌ Invalid file link parameter.", quote=True)
                return
        else:
            await message.reply_text("❌ Invalid link format.", quote=True)
            return

        temp_msg = await message.reply("Please wait...", quote=True)
        try:
            messages = await get_messages(client, ids)
        except Exception as e:
            logger.error(f"DarkFlix get_messages failed ({BRAND_OWNER}): {e}")
            try:
                await temp_msg.delete()
            except Exception:
                pass
            await message.reply_text("Something went wrong..!", quote=True)
            return

        try:
            await temp_msg.delete()
        except Exception:
            pass

        if not messages:
            await message.reply_text("❌ Requested files were not found.", quote=True)
            return

        track_msgs = []

        for msg in messages:
            if not msg:
                continue

            if bool(CUSTOM_CAPTION) & bool(msg.document):
                prev_cap = "" if not msg.caption else msg.caption.html
                fname = msg.document.file_name or ""
                try:
                    caption = CUSTOM_CAPTION.format(previouscaption=prev_cap, filename=fname)
                except Exception:
                    caption = prev_cap
            else:
                caption = "" if not msg.caption else msg.caption.html

            if DISABLE_CHANNEL_BUTTON:
                reply_markup = msg.reply_markup
            else:
                reply_markup = None

            if AUTO_DELETE_TIME and AUTO_DELETE_TIME > 0:
                try:
                    copied_msg_for_deletion = await msg.copy(
                        chat_id=user_id,
                        caption=caption,
                        parse_mode=ParseMode.HTML,
                        reply_markup=reply_markup,
                        protect_content=PROTECT_CONTENT,
                    )
                    if copied_msg_for_deletion:
                        track_msgs.append(copied_msg_for_deletion)
                    else:
                        print("Failed to copy message, skipping.")
                except FloodWait as e:
                    wait_time = getattr(e, "value", None) or getattr(e, "x", 5)
                    await asyncio.sleep(wait_time)
                    try:
                        copied_msg_for_deletion = await msg.copy(
                            chat_id=user_id,
                            caption=caption,
                            parse_mode=ParseMode.HTML,
                            reply_markup=reply_markup,
                            protect_content=PROTECT_CONTENT,
                        )
                        if copied_msg_for_deletion:
                            track_msgs.append(copied_msg_for_deletion)
                        else:
                            print("Failed to copy message after retry, skipping.")
                    except Exception as retry_err:
                        print(f"Error copying message after FloodWait: {retry_err}")
                except Exception as e:
                    print(f"Error copying message: {e}")
                    pass
            else:
                try:
                    await msg.copy(
                        chat_id=user_id,
                        caption=caption,
                        parse_mode=ParseMode.HTML,
                        reply_markup=reply_markup,
                        protect_content=PROTECT_CONTENT,
                    )
                    await asyncio.sleep(0.5)
                except FloodWait as e:
                    wait_time = getattr(e, "value", None) or getattr(e, "x", 5)
                    await asyncio.sleep(wait_time)
                    try:
                        await msg.copy(
                            chat_id=user_id,
                            caption=caption,
                            parse_mode=ParseMode.HTML,
                            reply_markup=reply_markup,
                            protect_content=PROTECT_CONTENT,
                        )
                    except Exception as retry_err:
                        logger.warning(f"DarkFlix copy retry failed: {retry_err}")
                except Exception as err:
                    logger.warning(f"DarkFlix copy skipped: {err}")
                    pass

        if track_msgs:
            delete_data = await client.send_message(
                chat_id=user_id,
                text=AUTO_DELETE_MSG.format(time=AUTO_DELETE_TIME),
            )
            # Schedule the file deletion task after all messages have been copied
            asyncio.create_task(delete_file(track_msgs, client, delete_data))
        else:
            print("No messages to track for deletion.")

        return
    else:
        reply_markup = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("😊 About Me", callback_data="about"),
                    InlineKeyboardButton("🔒 Close", callback_data="close"),
                ],
                [
                    InlineKeyboardButton("🎬 Movie Group", url=MOVIE_GROUP_URL),
                    InlineKeyboardButton("📢 Backup", url=f"https://t.me/{BACKUP_CHANNEL.lstrip('@')}"),
                ],
                [
                    InlineKeyboardButton("⚡ Owner (@DarkVIPown)", url=f"https://t.me/{OWNER_HANDLE.lstrip('@')}"),
                ],
            ]
        )
        active_start_template = START_MSG if START_MSG else DARKFLIX_WELCOME_FALLBACK
        formatted_start = _format_user_template(active_start_template, user)
        if START_PIC:  # Check if START_PIC has a value
            await message.reply_photo(
                photo=START_PIC,
                caption=formatted_start,
                reply_markup=reply_markup,
                quote=True,
            )
        else:  # If START_PIC is empty, send only the text
            await message.reply_text(
                text=formatted_start,
                reply_markup=reply_markup,
                disable_web_page_preview=True,
                quote=True,
            )
        return


# =====================================================================================##

WAIT_MSG = """<b>Processing ...</b>"""

REPLY_ERROR = """<code>Use this command as a replay to any telegram message with out any spaces.</code>"""

# =====================================================================================##


@Bot.on_message(filters.command("start") & filters.private)
async def not_joined(client: Client, message: Message):
    if not message.from_user:
        return
    user = message.from_user

    if bool(JOIN_REQUEST_ENABLE):
        invite = await client.create_chat_invite_link(
            chat_id=FORCE_SUB_CHANNEL,
            creates_join_request=True,
        )
        ButtonUrl = invite.invite_link
    else:
        ButtonUrl = getattr(client, "invitelink", None) or f"https://t.me/{BACKUP_CHANNEL.lstrip('@')}"

    buttons = [
        [
            InlineKeyboardButton(
                "Join Channel",
                url=ButtonUrl,
            )
        ]
    ]

    try:
        buttons.append(
            [
                InlineKeyboardButton(
                    text="Try Again",
                    url=f"https://t.me/{client.username}?start={message.command[1]}",
                )
            ]
        )
    except IndexError:
        pass

    await message.reply(
        text=_format_user_template(FORCE_MSG, user),
        reply_markup=InlineKeyboardMarkup(buttons),
        quote=True,
        disable_web_page_preview=True,
    )


@Bot.on_message(filters.command("users") & filters.private & filters.user(ADMINS))
async def get_users(client: Bot, message: Message):
    msg = await client.send_message(chat_id=message.chat.id, text=WAIT_MSG)
    users = await full_userbase()
    await msg.edit(f"{len(users)} users are using this DarkFlix bot ({BRAND_OWNER} • {BACKUP_CHANNEL})")


@Bot.on_message(filters.private & filters.command("broadcast") & filters.user(ADMINS))
async def send_text(client: Bot, message: Message):
    if message.reply_to_message:
        query = await full_userbase()
        broadcast_msg = message.reply_to_message
        total = 0
        successful = 0
        blocked = 0
        deleted = 0
        unsuccessful = 0

        pls_wait = await message.reply("<i>Broadcasting Message.. This will Take Some Time</i>", quote=True)
        for chat_id in query:
            try:
                await broadcast_msg.copy(chat_id)
                successful += 1
            except FloodWait as e:
                wait_time = getattr(e, "value", None) or getattr(e, "x", 5)
                await asyncio.sleep(wait_time)
                try:
                    await broadcast_msg.copy(chat_id)
                    successful += 1
                except Exception:
                    unsuccessful += 1
            except UserIsBlocked:
                await del_user(chat_id)
                blocked += 1
            except InputUserDeactivated:
                await del_user(chat_id)
                deleted += 1
            except Exception:
                unsuccessful += 1
                pass
            total += 1

        status = f"""<b><u>DarkFlix Broadcast Completed</u>

Total Users: <code>{total}</code>
Successful: <code>{successful}</code>
Blocked Users: <code>{blocked}</code>
Deleted Accounts: <code>{deleted}</code>
Unsuccessful: <code>{unsuccessful}</code>

<i>{BRAND_OWNER} • {BACKUP_CHANNEL} • {OWNER_HANDLE}</i></b>"""

        return await pls_wait.edit(status)

    else:
        msg = await message.reply(REPLY_ERROR, quote=True)
        await asyncio.sleep(8)
        try:
            await msg.delete()
        except Exception:
            pass
