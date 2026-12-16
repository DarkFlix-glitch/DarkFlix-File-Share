
# (©) Shiva Tiwari | DarkFlix
# Backup: @allhty4ku | Owner: @DarkVIPown
# ALL-IN-ONE: Start + Force Sub + Sudo + Ban + Premium
# Broadcast + Reactions + Payment Approval

from __future__ import annotations

import os
import random
import secrets
import asyncio
import logging

from datetime import datetime, timedelta, timezone

from pyrogram import Client, filters
from pyrogram.enums import ChatMemberStatus, ParseMode
from pyrogram.errors import (
    FloodWait,
    InputUserDeactivated,
    UserIsBlocked,
    UserNotParticipant,
)
from pyrogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from bot import Bot

from config import (
    ADMINS,
    OWNER_ID,
    FORCE_MSG,
    CUSTOM_CAPTION,
    DISABLE_CHANNEL_BUTTON,
    PROTECT_CONTENT,
    START_PIC,
    AUTO_DELETE_TIME,
    AUTO_DELETE_MSG,
    CHANNEL_ID,
    BRAND_OWNER,
    BACKUP_CHANNEL,
    OWNER_HANDLE,
    MOVIE_GROUP_URL,
    PAYMENT_HUB,
    PAYMENT_MODES_TEXT,
    ZERO_REFUND_NOTICE,
)

from helper_func import decode, get_messages, delete_file

from database.database import (
    add_fsub,
    add_premium,
    add_sudo,
    add_user,
    ban_user,
    del_fsub,
    del_sudo,
    del_user,
    full_userbase,
    get_ban_list,
    get_fsub_list,
    get_premium,
    get_premium_list,
    get_sudo_list,
    is_banned,
    is_premium,
    is_sudo,
    premium_ids,
    pop_expired_premium,
    pop_expiring_soon,
    remove_premium,
    reset_premium_reminder,
    total_users,
    unban_user,
)

logger = logging.getLogger(__name__)
log = logger


# ======================================================================
# SHARED HELPERS
# ======================================================================

def link_of(handle: str) -> str:
    return f"https://t.me/{handle.lstrip('@')}"


def fmt_dt(dt: datetime) -> str:
    """UTC datetime ko IST mein display karo."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    ist = dt.astimezone(
        timezone(timedelta(hours=5, minutes=30))
    )
    return ist.strftime("%d %b %Y, %I:%M %p") + " IST"


async def del_msg(message, delay: int = 0) -> None:
    """Command/message ko silently delete karo."""
    try:
        if delay:
            await asyncio.sleep(delay)
        await message.delete()
    except Exception:
        pass


# ======================================================================
# STAFF FILTERS
# ======================================================================

async def is_staff(user_id: int) -> bool:
    return (
        user_id == OWNER_ID
        or user_id in ADMINS
        or await is_sudo(user_id)
    )


async def _staff(_, __, message) -> bool:
    return (
        bool(message.from_user)
        and await is_staff(message.from_user.id)
    )


async def _owner(_, __, message) -> bool:
    return (
        bool(message.from_user)
        and message.from_user.id == OWNER_ID
    )


async def _not_cmd(_, __, message) -> bool:
    return not (message.text or "").startswith("/")


staff = filters.create(_staff, name="DarkFlixStaff")
owner = filters.create(_owner, name="DarkFlixOwner")
not_command = filters.create(_not_cmd, name="DarkFlixNotCommand")


async def plan_badge(user_id: int) -> str:
    if await is_staff(user_id):
        return "👑 Staff"

    return (
        "💎 Premium"
        if await is_premium(user_id)
        else "🆓 Free"
    )


# ======================================================================
# DYNAMIC FORCE SUB
# ======================================================================

_INVITES: dict[int, tuple[str, str | None]] = {}


def forget_channel(channel_id: int) -> None:
    _INVITES.pop(int(channel_id), None)


async def _channel_info(
    client,
    ch: int,
) -> tuple[str, str | None]:

    if ch in _INVITES:
        return _INVITES[ch]

    title = str(ch)
    link = None

    try:
        chat = await client.get_chat(ch)
        title = chat.title or title

        if chat.username:
            link = f"https://t.me/{chat.username}"
        else:
            invite = await client.create_chat_invite_link(ch)
            link = invite.invite_link

        _INVITES[ch] = (title, link)

    except Exception as e:
        log.warning(
            "DarkFlix invite link failed for %s: %s",
            ch,
            e,
        )

    return title, link


async def missing_channels(
    client,
    user_id: int,
) -> list[int]:
    """Database ke dynamic force-sub channels check karo."""

    missing: list[int] = []

    channels = await get_fsub_list()

    for ch in channels:

        for attempt in range(2):

            try:
                member = await client.get_chat_member(
                    ch,
                    user_id,
                )

                if member.status in (
                    ChatMemberStatus.LEFT,
                    ChatMemberStatus.BANNED,
                ):
                    missing.append(ch)

                break

            except UserNotParticipant:
                missing.append(ch)
                break

            except FloodWait as e:
                wait_time = (
                    getattr(e, "value", None)
                    or getattr(e, "x", 5)
                )
                await asyncio.sleep(wait_time)

            except Exception as e:
                log.warning(
                    "DarkFlix fsub check skipped for %s: %s",
                    ch,
                    e,
                )
                break

    return missing


async def fsub_markup(
    client,
    missing: list[int],
    payload: str = "",
) -> InlineKeyboardMarkup:

    rows = []

    for ch in missing:
        title, link = await _channel_info(client, ch)

        if link:
            rows.append(
                [
                    InlineKeyboardButton(
                        f"🟢 Join {title}"[:60],
                        url=link,
                    )
                ]
            )

    if payload:
        username = (
            getattr(client, "username", None)
            or (await client.get_me()).username
        )

        rows.append(
            [
                InlineKeyboardButton(
                    "🔵 Try Again",
                    url=f"https://t.me/{username}?start={payload}",
                )
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    "🔵 Try Again",
                    callback_data="recheck",
                )
            ]
        )

    return InlineKeyboardMarkup(rows)


# ======================================================================
# PREMIUM EXPIRY / REMINDER SYSTEM
# ======================================================================

_task: asyncio.Task | None = None


async def _safe_send(
    client,
    user_id: int,
    text: str,
) -> bool:

    try:
        await client.send_message(
            user_id,
            text,
            disable_web_page_preview=True,
        )
        return True

    except FloodWait as e:

        wait_time = (
            getattr(e, "value", None)
            or getattr(e, "x", 5)
        )

        await asyncio.sleep(wait_time)

        try:
            await client.send_message(
                user_id,
                text,
                disable_web_page_preview=True,
            )
            return True

        except Exception as err:
            log.warning(
                "Reminder retry failed for %s: %s",
                user_id,
                err,
            )

    except Exception as e:
        log.warning(
            "Reminder failed for %s: %s",
            user_id,
            e,
        )

    return False


async def _expiry_loop(client) -> None:

    while True:

        try:
            # ------------------------------
            # Upcoming expiry reminders
            # ------------------------------

            reminders = await pop_expiring_soon(24)

            for uid, exp in reminders:

                sent = await _safe_send(
                    client,
                    uid,
                    "⏰ <b>Premium Reminder</b>\n\n"
                    f"Aapka premium <b>{fmt_dt(exp)}</b> ko expire hoga.\n"
                    "Renew ke liye /plans use karein.",
                )

                if not sent:
                    try:
                        await reset_premium_reminder(uid)
                    except Exception:
                        log.exception(
                            "Reminder reset failed for %s",
                            uid,
                        )

            # ------------------------------
            # Expired premium users
            # ------------------------------

            expired_users = await pop_expired_premium()

            for uid in expired_users:

                await _safe_send(
                    client,
                    uid,
                    "⌛ <b>Premium Expired</b>\n\n"
                    "Aapka premium khatam ho gaya hai.\n"
                    "Dobara lene ke liye /plans use karein.",
                )

        except asyncio.CancelledError:
            raise

        except Exception:
            log.exception(
                "DarkFlix expiry loop error"
            )

        await asyncio.sleep(1800)


def ensure_expiry_task(client) -> None:
    global _task

    if _task is not None and not _task.done():
        return

    _task = asyncio.get_running_loop().create_task(
        _expiry_loop(client),
        name="DarkFlixPremiumExpiry",
    )


# ======================================================================
# WELCOME MESSAGE
# ======================================================================

DARKFLIX_WELCOME = """<b>♛ <a href="https://t.me/allhty4ku">𝐃𝐀𝐑𝐊𝐅𝐋𝐈𝐗 • 𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐃𝐄𝐒𝐊</a> ♛</b>
⚡ <i>Powered by Shiva Tiwari • Verified DarkFlix Network</i>

<blockquote><i>Swagat hai {mention}!
Yahan aapko fast delivery, verified links aur official updates milte hain.
Movies & series ke liye hamare search group se judein, aur orders/support ke liye official handles use karein.</i></blockquote>

🟢 <b>𝐔𝐒𝐄𝐑 𝐃𝐄𝐓𝐀𝐈𝐋𝐒</b>
• 👤 <b>Name:</b> {mention}
• 🏷️ <b>Username:</b> <code>{username}</code>
• 🆔 <b>User ID:</b> <code>{id}</code>
• 💎 <b>Plan:</b> {plan}

🟣 <b>𝐎𝐅𝐅𝐈𝐂𝐈𝐀𝐋 𝐍𝐄𝐓𝐖𝐎𝐑𝐊</b>
• 📢 <b>Main Backup:</b> <a href="https://t.me/allhty4ku"><b>@allhty4ku</b></a>
• 🎬 <b>Movie Group:</b> <a href="https://t.me/+X5WG9KxYY6xjMGY1"><b>Join Search Group</b></a>
• 🤖 <b>Movie Bot:</b> <a href="https://t.me/Movdx_bot"><b>@Movdx_bot</b></a>
• 💬 <b>Support Bot:</b> <a href="https://t.me/Seeai_bbot"><b>@Seeai_bbot</b></a>
• 💳 <b>Payment Proofs:</b> <a href="https://t.me/allpaymenthub24h"><b>@allpaymenthub24h</b></a>
• 👑 <b>Owner:</b> <a href="https://t.me/DarkVIPown"><b>@DarkVIPown</b></a>

⚠️ <b>Strict Zero Refund Policy:</b> All delivered files, subscriptions, and digital orders are final.

<tg-spoiler><b><i>✦･ﾟ: 👑 <a href="https://t.me/DarkVIPown">@DarkVIPown</a> • 𝐃𝐀𝐑𝐊𝐅𝐋𝐈𝐗 (Shiva Tiwari) 👑 :･ﾟ✦</i></b></tg-spoiler>"""


def _db_abs_id(client: Client) -> int:
    db_channel = getattr(client, "db_channel", None)

    channel_id = (
        db_channel.id
        if db_channel
        else CHANNEL_ID
    )

    result = abs(int(channel_id))

    if result == 0:
        raise ValueError("Invalid database channel ID.")

    return result


def _format(
    template: str,
    user,
    plan: str,
) -> str:

    data = {
        "first": user.first_name or "",
        "last": user.last_name or "",
        "username": (
            f"@{user.username}"
            if user.username
            else "Not set"
        ),
        "mention": user.mention,
        "id": user.id,
        "plan": plan,
    }

    try:
        return template.format(**data)
    except Exception:
        return template


def _welcome_markup() -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "💎 Premium Plans",
                    callback_data="plans",
                ),
                InlineKeyboardButton(
                    "🔵 My Plan",
                    callback_data="myplan",
                ),
            ],
            [
                InlineKeyboardButton(
                    "🟢 Movie Group",
                    url=MOVIE_GROUP_URL,
                ),
                InlineKeyboardButton(
                    "🟣 Backup",
                    url=link_of(BACKUP_CHANNEL),
                ),
            ],
            [
                InlineKeyboardButton(
                    "👑 Owner",
                    url=link_of(OWNER_HANDLE),
                ),
                InlineKeyboardButton(
                    "😊 About",
                    callback_data="about",
                ),
            ],
            [
                InlineKeyboardButton(
                    "🔴 Close",
                    callback_data="close",
                )
            ],
        ]
    )


async def _copy_one(
    msg: Message,
    chat_id: int,
    caption: str,
    markup,
    protect: bool,
):

    for attempt in range(2):

        try:
            return await msg.copy(
                chat_id=chat_id,
                caption=caption,
                parse_mode=ParseMode.HTML,
                reply_markup=markup,
                protect_content=protect,
            )

        except FloodWait as e:
            wait_time = (
                getattr(e, "value", None)
                or getattr(e, "x", 5)
            )
            await asyncio.sleep(wait_time)

        except Exception as err:
            logger.warning(
                "DarkFlix copy skipped: %s",
                err,
            )
            return None

    return None


async def _reply(
    message: Message,
    text: str,
    **kw,
):
    return await message.reply_text(
        text,
        quote=False,
        disable_web_page_preview=True,
        **kw,
    )


async def _send_welcome(
    client: Client,
    message: Message,
):

    user = message.from_user

    template = (
        os.environ.get("START_MESSAGE")
        or DARKFLIX_WELCOME
    )

    text = _format(
        template,
        user,
        await plan_badge(user.id),
    )

    markup = _welcome_markup()

    if START_PIC:

        try:
            if len(text) <= 1024:

                await message.reply_photo(
                    photo=START_PIC,
                    caption=text,
                    reply_markup=markup,
                    quote=False,
                )

            else:

                await message.reply_photo(
                    photo=START_PIC,
                    quote=False,
                )

                await _reply(
                    message,
                    text,
                    reply_markup=markup,
                )

            return

        except Exception as e:
            logger.warning(
                "DarkFlix START_PIC failed: %s",
                e,
            )

    await _reply(
        message,
        text,
        reply_markup=markup,
    )


# ======================================================================
# FILE DELIVERY
# ======================================================================

async def _deliver(
    client: Client,
    message: Message,
    payload: str,
    vip: bool,
):

    user_id = message.from_user.id

    try:
        # decode() synchronous function hai.
        argument = decode(payload).split("-")

    except Exception as e:
        logger.warning(
            "DarkFlix invalid payload: %s",
            e,
        )

        await _reply(
            message,
            "❌ <b>Invalid or corrupted link.</b>",
        )
        return

    try:
        db_abs = _db_abs_id(client)

        if len(argument) == 3:

            start = int(argument[1]) // db_abs
            end = int(argument[2]) // db_abs

            step = 1 if start <= end else -1

            ids = list(
                range(start, end + step, step)
            )

        elif len(argument) == 2:

            ids = [
                int(argument[1]) // db_abs
            ]

        else:
            raise ValueError("Invalid payload format.")

        if not ids or any(i <= 0 for i in ids):
            raise ValueError("Invalid message IDs.")

    except Exception:
        await _reply(
            message,
            "❌ <b>Invalid link format.</b>",
        )
        return

    temp_msg = await _reply(
        message,
        "⏳ <b>Fetching your files...</b>",
    )

    try:
        messages = await get_messages(
            client,
            ids,
        )

    except Exception as e:
        logger.exception(
            "DarkFlix get_messages failed: %s",
            e,
        )

        await temp_msg.edit_text(
            "❌ <b>Something went wrong. Please try again.</b>"
        )
        return

    try:
        await temp_msg.delete()
    except Exception:
        pass

    if not messages:
        await _reply(
            message,
            "❌ <b>Requested files were not found.</b>",
        )
        return

    auto_delete = (
        bool(AUTO_DELETE_TIME and AUTO_DELETE_TIME > 0)
        and not vip
    )

    protect = (
        bool(PROTECT_CONTENT)
        and not vip
    )

    track_msgs = []

    for msg in messages:

        if not msg:
            continue

        if CUSTOM_CAPTION and msg.document:

            prev_cap = (
                ""
                if not msg.caption
                else msg.caption.html
            )

            fname = (
                msg.document.file_name
                or ""
            )

            try:
                caption = CUSTOM_CAPTION.format(
                    previouscaption=prev_cap,
                    filename=fname,
                )

            except Exception:
                caption = prev_cap

        else:
            caption = (
                ""
                if not msg.caption
                else msg.caption.html
            )

        # DISABLE_CHANNEL_BUTTON=True hone par buttons hide honge.
        markup = (
            None
            if DISABLE_CHANNEL_BUTTON
            else msg.reply_markup
        )

        copied = await _copy_one(
            msg,
            user_id,
            caption,
            markup,
            protect,
        )

        if copied and auto_delete:
            track_msgs.append(copied)

        await asyncio.sleep(0.5)

    if track_msgs:

        try:
            notice = AUTO_DELETE_MSG.format(
                time=AUTO_DELETE_TIME
            )

        except Exception:
            notice = (
                "⚡ <b>DarkFlix Notice:</b> "
                f"Files will be deleted in {AUTO_DELETE_TIME} seconds."
            )

        try:
            delete_data = await client.send_message(
                chat_id=user_id,
                text=notice,
            )

            asyncio.create_task(
                delete_file(
                    track_msgs,
                    client,
                    delete_data,
                )
            )

        except Exception:
            logger.exception(
                "Auto-delete task could not be scheduled."
            )


# ======================================================================
# START COMMAND
# ======================================================================

@Bot.on_message(
    filters.command("start") & filters.private
)
async def start_command(
    client: Client,
    message: Message,
):

    user = message.from_user

    if not user:
        return

    uid = user.id

    staff_user = await is_staff(uid)

    if not staff_user and await is_banned(uid):
        return

    ensure_expiry_task(client)

    try:
        await add_user(uid)

    except Exception as e:
        logger.warning(
            "DarkFlix user register warning: %s",
            e,
        )

    text = message.text or ""

    payload = (
        text.split(" ", 1)[1].strip()
        if " " in text
        else ""
    )

    vip = (
        staff_user
        or await is_premium(uid)
    )

    if not vip:

        missing = await missing_channels(
            client,
            uid,
        )

        if missing:

            force_text = _format(
                FORCE_MSG,
                user,
                "🆓 Free",
            )

            await _reply(
                message,
                force_text,
                reply_markup=await fsub_markup(
                    client,
                    missing,
                    payload,
                ),
            )

            await del_msg(message)
            return

    if payload:
        await _deliver(
            client,
            message,
            payload,
            vip,
        )

    else:
        await _send_welcome(
            client,
            message,
        )

    await del_msg(message)


# ======================================================================
# FORCE SUB RECHECK
# ======================================================================

@Bot.on_callback_query(
    filters.regex(r"^recheck$")
)
async def recheck(
    client: Client,
    query: CallbackQuery,
):

    uid = query.from_user.id

    if await is_banned(uid):
        return await query.answer(
            "Access denied.",
            show_alert=True,
        )

    if not (
        await is_staff(uid)
        or await is_premium(uid)
    ):

        missing = await missing_channels(
            client,
            uid,
        )

        if missing:
            return await query.answer(
                "❌ Pehle sabhi channels join karo!",
                show_alert=True,
            )

    await query.answer(
        "✅ Verification Complete!"
    )

    try:
        await query.message.edit_text(
            "✅ <b>Verification Complete</b>\n\n"
            "Ab /start bhejein."
        )

    except Exception:
        pass


# ======================================================================
# ADMIN PANEL
# ======================================================================

SIGN = (
    f"<i>⚡ DarkFlix • {BRAND_OWNER} • {OWNER_HANDLE}</i>"
)


def _args(message: Message) -> list[str]:
    return (
        message.command[1:]
        if message.command
        else []
    )


def _target(message: Message):
    args = _args(message)

    if (
        message.reply_to_message
        and message.reply_to_message.from_user
    ):
        return (
            message.reply_to_message.from_user.id,
            args,
        )

    if args and args[0].lstrip("-").isdigit():
        return (
            int(args[0]),
            args[1:],
        )

    return None, args


async def _say(
    message: Message,
    text: str,
    **kw,
):

    sent = await message.reply_text(
        text,
        quote=False,
        disable_web_page_preview=True,
        **kw,
    )

    await del_msg(message)

    return sent


async def _usage(
    message: Message,
    usage: str,
):
    return await _say(
        message,
        f"⚠️ <b>Usage:</b>\n<code>{usage}</code>",
    )


def _mention(uid: int) -> str:
    return (
        f'<a href="tg://user?id={uid}">{uid}</a>'
    )


# ======================================================================
# SUDO
# ======================================================================

@Bot.on_message(
    filters.private & owner & filters.command("addsudo")
)
async def addsudo_cmd(client, message):

    uid, _ = _target(message)

    if not uid:
        return await _usage(
            message,
            "/addsudo <user_id> (ya kisi message ko reply)",
        )

    if uid in ADMINS or uid == OWNER_ID:
        return await _say(
            message,
            "ℹ️ <b>Ye user pehle se Owner/Admin hai.</b>",
        )

    new = await add_sudo(uid)

    await _say(
        message,
        (
            f"✅ <b>Sudo added:</b> {_mention(uid)}"
            if new
            else f"ℹ️ {_mention(uid)} <b>pehle se sudo hai.</b>"
        ),
    )


@Bot.on_message(
    filters.private & owner & filters.command("delsudo")
)
async def delsudo_cmd(client, message):

    uid, _ = _target(message)

    if not uid:
        return await _usage(
            message,
            "/delsudo <user_id>",
        )

    ok = await del_sudo(uid)

    await _say(
        message,
        (
            f"✅ <b>Sudo removed:</b> {_mention(uid)}"
            if ok
            else "ℹ️ <b>Ye user sudo nahi tha.</b>"
        ),
    )


@Bot.on_message(
    filters.private & staff & filters.command("sudolist")
)
async def sudolist_cmd(client, message):

    sudos = await get_sudo_list()

    lines = [
        f"👑 {_mention(i)}"
        for i in ADMINS
    ]

    lines += [
        f"🛡 {_mention(i)}"
        for i in sudos
        if i not in ADMINS
    ]

    await _say(
        message,
        "🛡 <b>Staff List</b>\n\n"
        + "\n".join(lines)
        + f"\n\n{SIGN}",
    )


# ======================================================================
# FORCE SUB ADMIN COMMANDS
# ======================================================================

@Bot.on_message(
    filters.private & staff & filters.command("addfsub")
)
async def addfsub_cmd(client, message):

    args = _args(message)

    if not args or not args[0].lstrip("-").isdigit():
        return await _usage(
            message,
            "/addfsub <channel_id> (jaise -1001234567890)",
        )

    ch = int(args[0])

    try:
        chat = await client.get_chat(ch)

        bot_me = await client.get_me()

        me = await client.get_chat_member(
            ch,
            bot_me.id,
        )

        if me.status not in (
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.OWNER,
        ):
            return await _say(
                message,
                "❌ <b>Bot us channel mein admin nahi hai.</b>\n"
                "Pehle bot ko admin banao.",
            )

    except Exception as e:
        logger.warning(
            "addfsub failed: %s",
            e,
        )

        return await _say(
            message,
            "❌ <b>Channel nahi mila ya bot us mein member/admin nahi hai.</b>",
        )

    new = await add_fsub(ch)

    forget_channel(ch)

    await _say(
        message,
        (
            f"✅ <b>Force Sub added</b>\n\n"
            f"📢 {chat.title}\n"
            f"🆔 <code>{ch}</code>"
            if new
            else
            f"ℹ️ <b>Ye channel pehle se list mein hai:</b> {chat.title}"
        ),
    )


@Bot.on_message(
    filters.private & staff & filters.command("delfsub")
)
async def delfsub_cmd(client, message):

    args = _args(message)

    if not args or not args[0].lstrip("-").isdigit():
        return await _usage(
            message,
            "/delfsub <channel_id>",
        )

    ch = int(args[0])

    ok = await del_fsub(ch)

    forget_channel(ch)

    await _say(
        message,
        (
            f"✅ <b>Force Sub removed:</b> <code>{ch}</code>"
            if ok
            else "ℹ️ <b>Ye channel list mein nahi tha.</b>"
        ),
    )


@Bot.on_message(
    filters.private & staff & filters.command("fsublist")
)
async def fsublist_cmd(client, message):

    chans = await get_fsub_list()

    if not chans:
        return await _say(
            message,
            "ℹ️ <b>Koi force-sub channel set nahi hai.</b>",
        )

    lines = []

    for i, ch in enumerate(chans, 1):

        try:
            title = (
                await client.get_chat(ch)
            ).title

        except Exception:
            title = "Unknown (bot admin check karo)"

        lines.append(
            f"{i}. 📢 <b>{title}</b>\n"
            f"    🆔 <code>{ch}</code>"
        )

    await _say(
        message,
        "📢 <b>Force Sub Channels</b>\n\n"
        + "\n".join(lines)
        + f"\n\n{SIGN}",
    )


# ======================================================================
# BAN / UNBAN
# ======================================================================

@Bot.on_message(
    filters.private & staff & filters.command("ban")
)
async def ban_cmd(client, message):

    uid, rest = _target(message)

    if not uid:
        return await _usage(
            message,
            "/ban <user_id> [reason]",
        )

    if await is_staff(uid):
        return await _say(
            message,
            "⛔ <b>Staff ko ban nahi kar sakte.</b>",
        )

    new = await ban_user(
        uid,
        " ".join(rest),
    )

    await _say(
        message,
        (
            f"🚫 <b>Banned:</b> {_mention(uid)}"
            if new
            else f"ℹ️ {_mention(uid)} <b>pehle se banned hai.</b>"
        ),
    )


@Bot.on_message(
    filters.private & staff & filters.command("unban")
)
async def unban_cmd(client, message):

    uid, _ = _target(message)

    if not uid:
        return await _usage(
            message,
            "/unban <user_id>",
        )

    ok = await unban_user(uid)

    await _say(
        message,
        (
            f"✅ <b>Unbanned:</b> {_mention(uid)}"
            if ok
            else "ℹ️ <b>Ye user banned nahi tha.</b>"
        ),
    )


@Bot.on_message(
    filters.private & staff & filters.command("banlist")
)
async def banlist_cmd(client, message):

    bans = await get_ban_list()

    if not bans:
        return await _say(
            message,
            "ℹ️ <b>Koi banned user nahi hai.</b>",
        )

    lines = [
        f"🚫 {_mention(b['_id'])}"
        + (
            f" — <i>{str(b['reason'])[:40]}</i>"
            if b.get("reason")
            else ""
        )
        for b in bans[:50]
    ]

    await _say(
        message,
        f"🚫 <b>Banned Users ({len(bans)})</b>\n\n"
        + "\n".join(lines)
        + f"\n\n{SIGN}",
    )


# ======================================================================
# PREMIUM ADMIN
# ======================================================================

@Bot.on_message(
    filters.private & staff & filters.command("addpremium")
)
async def addpremium_cmd(client, message):

    uid, rest = _target(message)

    if (
        not uid
        or not rest
        or not rest[0].isdigit()
        or int(rest[0]) <= 0
    ):
        return await _usage(
            message,
            "/addpremium <user_id> <days> [plan name]",
        )

    days = int(rest[0])
    plan = " ".join(rest[1:]) or "Premium"

    expiry = await add_premium(
        uid,
        days,
        plan,
    )

    await _say(
        message,
        "💎 <b>Premium Activated</b>\n\n"
        f"👤 {_mention(uid)}\n"
        f"📦 Plan: <b>{plan}</b>\n"
        f"⏳ Days: <b>{days}</b>\n"
        f"📅 Valid till: <b>{fmt_dt(expiry)}</b>\n\n"
        f"{SIGN}",
    )

    try:
        await client.send_message(
            uid,
            "🎉 <b>Premium Activated!</b>\n\n"
            f"📦 Plan: <b>{plan}</b>\n"
            f"📅 Valid till: <b>{fmt_dt(expiry)}</b>\n\n"
            f"{SIGN}",
        )

    except Exception:
        pass


@Bot.on_message(
    filters.private & staff & filters.command("removepremium")
)
async def removepremium_cmd(client, message):

    uid, _ = _target(message)

    if not uid:
        return await _usage(
            message,
            "/removepremium <user_id>",
        )

    ok = await remove_premium(uid)

    await _say(
        message,
        (
            f"✅ <b>Premium removed:</b> {_mention(uid)}"
            if ok
            else "ℹ️ <b>Is user ke paas premium nahi tha.</b>"
        ),
    )


@Bot.on_message(
    filters.private & staff & filters.command("premiumlist")
)
async def premiumlist_cmd(client, message):

    docs = await get_premium_list()

    if not docs:
        return await _say(
            message,
            "ℹ️ <b>Koi premium user nahi hai.</b>",
        )

    lines = [
        f"💎 {_mention(d['_id'])} • "
        f"{d.get('plan', 'Premium')} • "
        f"till {fmt_dt(d['expiry'])}"
        for d in docs[:40]
    ]

    await _say(
        message,
        f"💎 <b>Premium Users ({len(docs)})</b>\n\n"
        + "\n".join(lines)
        + f"\n\n{SIGN}",
    )


# ======================================================================
# USERS / CONTROL PANEL
# ======================================================================

@Bot.on_message(
    filters.private & staff & filters.command("users")
)
async def users_cmd(client, message):

    await _say(
        message,
        f"👥 <b>Total Users:</b> "
        f"<code>{await total_users()}</code>\n\n{SIGN}",
    )


@Bot.on_message(
    filters.private & staff & filters.command("panel")
)
async def panel_cmd(client, message):

    text = (
        "⚡ <b>DarkFlix Control Panel</b>\n\n"
        f"👥 Users: <code>{await total_users()}</code>\n"
        f"💎 Premium: <code>{len(await premium_ids())}</code>\n"
        f"🚫 Banned: <code>{len(await get_ban_list())}</code>\n"
        f"🛡 Sudo: <code>{len(await get_sudo_list())}</code>\n"
        f"📢 Force Sub: <code>{len(await get_fsub_list())}</code>\n\n"
        "🛡 <b>Sudo</b>\n"
        "/addsudo • /delsudo • /sudolist\n\n"
        "📢 <b>Force Sub</b>\n"
        "/addfsub • /delfsub • /fsublist\n\n"
        "🚫 <b>Ban</b>\n"
        "/ban • /unban • /banlist\n\n"
        "💎 <b>Premium</b>\n"
        "/addpremium • /removepremium • /premiumlist\n\n"
        "📡 <b>Broadcast (HTML)</b>\n"
        "/broadcast • /pbroadcast • /dbroadcast <seconds>\n\n"
        "🔗 <b>Links</b>\n"
        "/genlink • /batch\n\n"
        f"{SIGN}"
    )

    await _say(message, text)


# ======================================================================
# BROADCAST
# ======================================================================

async def _send_one(
    client: Client,
    uid: int,
    source: Message | None,
    html_text: str | None,
):

    if source:
        return await source.copy(uid)

    return await client.send_message(
        uid,
        html_text,
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


async def _run_broadcast(
    client,
    status: Message,
    ids,
    source,
    html_text,
    delete_after: int,
):

    total = 0
    ok = 0
    blocked = 0
    deleted = 0
    failed = 0

    for uid in ids:

        total += 1

        try:

            try:
                sent = await _send_one(
                    client,
                    uid,
                    source,
                    html_text,
                )

            except FloodWait as e:

                wait_time = (
                    getattr(e, "value", None)
                    or getattr(e, "x", 5)
                )

                await asyncio.sleep(wait_time)

                sent = await _send_one(
                    client,
                    uid,
                    source,
                    html_text,
                )

            ok += 1

            if delete_after and sent:
                asyncio.create_task(
                    del_msg(sent, delete_after)
                )

        except UserIsBlocked:
            await del_user(uid)
            blocked += 1

        except InputUserDeactivated:
            await del_user(uid)
            deleted += 1

        except Exception:
            failed += 1

        await asyncio.sleep(0.05)

    try:
        await status.edit_text(
            "📡 <b>DarkFlix Broadcast Completed</b>\n\n"
            f"👥 Total: <code>{total}</code>\n"
            f"✅ Successful: <code>{ok}</code>\n"
            f"🚫 Blocked: <code>{blocked}</code>\n"
            f"🗑 Deleted Accounts: <code>{deleted}</code>\n"
            f"❌ Failed: <code>{failed}</code>\n\n"
            f"<i>{BRAND_OWNER} • {BACKUP_CHANNEL} • {OWNER_HANDLE}</i>"
        )

    except Exception:
        logger.exception("Broadcast status update failed.")


async def _broadcast(
    client: Client,
    message: Message,
    mode: str,
):

    delete_after = 0

    if mode == "del":

        parts = (
            (message.text or "").split(None, 2)
        )

        if (
            len(parts) < 2
            or not parts[1].isdigit()
        ):
            return await _usage(
                message,
                "/dbroadcast <seconds> (reply) ya "
                "/dbroadcast <seconds> <html text>",
            )

        delete_after = int(parts[1])

        html_text = (
            parts[2]
            if len(parts) > 2
            else None
        )

    else:

        parts = (
            (message.text or "").split(None, 1)
        )

        html_text = (
            parts[1]
            if len(parts) > 1
            else None
        )

    source = message.reply_to_message

    if not source and not html_text:
        return await _usage(
            message,
            "Kisi post ko reply karke /broadcast\n"
            "ya /broadcast <b>HTML</b> text",
        )

    ids = (
        await premium_ids()
        if mode == "premium"
        else await full_userbase()
    )

    banned = {
        b["_id"]
        for b in await get_ban_list()
    }

    ids = [
        uid
        for uid in ids
        if uid not in banned
    ]

    status = await message.reply_text(
        f"📡 <b>Broadcasting to {len(ids)} users...</b>\n"
        "<i>Isme thoda time lagega.</i>",
        quote=False,
    )

    await del_msg(message)

    asyncio.create_task(
        _run_broadcast(
            client,
            status,
            ids,
            source,
            html_text,
            delete_after,
        )
    )


@Bot.on_message(
    filters.private & staff & filters.command("broadcast")
)
async def broadcast_cmd(client, message):
    await _broadcast(client, message, "all")


@Bot.on_message(
    filters.private & staff & filters.command("pbroadcast")
)
async def pbroadcast_cmd(client, message):
    await _broadcast(client, message, "premium")


@Bot.on_message(
    filters.private & staff & filters.command("dbroadcast")
)
async def dbroadcast_cmd(client, message):
    await _broadcast(client, message, "del")


# ======================================================================
# PREMIUM PLANS / PAYMENT
# ======================================================================

PLANS = {
    "7d": {
        "name": "Starter",
        "days": 7,
        "price": 49,
        "icon": "🟢",
    },
    "30d": {
        "name": "Pro",
        "days": 30,
        "price": 149,
        "icon": "🔵",
    },
    "90d": {
        "name": "Elite",
        "days": 90,
        "price": 349,
        "icon": "🟣",
    },
}

UPI_ID = os.environ.get(
    "UPI_ID",
    "",
).strip()


_pending: dict[int, str] = {}
_handled: set[str] = set()


def _plans_text() -> str:

    lines = [
        f"{p['icon']} <b>{p['name']}</b> • "
        f"{p['days']} Days • <b>₹{p['price']}</b>"
        for p in PLANS.values()
    ]

    return (
        "💎 <b>DarkFlix Premium Plans</b>\n\n"
        "✨ <b>Premium Benefits</b>\n"
        "✅ Force-subscribe nahi\n"
        "✅ Auto-delete nahi\n"
        "✅ Forward/save allowed\n\n"
        "📦 <b>Plans</b>\n"
        + "\n".join(lines)
        + "\n\n"
        f"💳 <b>Payment:</b> {PAYMENT_MODES_TEXT}\n"
        f"🧾 <b>Proofs:</b> {PAYMENT_HUB}\n\n"
        f"⚠️ <i>{ZERO_REFUND_NOTICE}</i>"
    )


def _plans_markup() -> InlineKeyboardMarkup:

    rows = [
        [
            InlineKeyboardButton(
                f"{p['icon']} {p['name']} • "
                f"{p['days']}D • ₹{p['price']}",
                callback_data=f"buy:{k}",
            )
        ]
        for k, p in PLANS.items()
    ]

    rows.append(
        [
            InlineKeyboardButton(
                "🔵 My Plan",
                callback_data="myplan",
            ),
            InlineKeyboardButton(
                "🔴 Close",
                callback_data="close",
            ),
        ]
    )

    return InlineKeyboardMarkup(rows)


async def _show(
    event,
    text: str,
    markup=None,
):

    if isinstance(event, CallbackQuery):

        try:
            await event.message.edit_text(
                text,
                reply_markup=markup,
                disable_web_page_preview=True,
            )

        except Exception:
            pass

    else:

        await event.reply_text(
            text,
            reply_markup=markup,
            quote=False,
            disable_web_page_preview=True,
        )

        await del_msg(event)


# ======================================================================
# PLANS COMMANDS
# ======================================================================

@Bot.on_message(
    filters.private & filters.command("plans")
)
async def plans_cmd(client, message):

    if (
        message.from_user
        and await is_banned(message.from_user.id)
    ):
        return

    await _show(
        message,
        _plans_text(),
        _plans_markup(),
    )


@Bot.on_callback_query(
    filters.regex(r"^plans$")
)
async def plans_cb(client, query):

    if await is_banned(query.from_user.id):
        return await query.answer(
            "Access denied.",
            show_alert=True,
        )

    await query.answer()

    await _show(
        query,
        _plans_text(),
        _plans_markup(),
    )


async def _myplan_text(
    uid: int,
) -> tuple[str, InlineKeyboardMarkup]:

    doc = await get_premium(uid)

    if doc:

        text = (
            "💎 <b>Your Plan</b>\n\n"
            f"📦 Plan: <b>{doc.get('plan', 'Premium')}</b>\n"
            f"📅 Valid till: <b>{fmt_dt(doc['expiry'])}</b>\n\n"
            "✅ Force-sub aur auto-delete aap par lagu nahi."
        )

        markup = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "🟢 Renew / Extend",
                        callback_data="plans",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🔴 Close",
                        callback_data="close",
                    )
                ],
            ]
        )

    else:

        text = (
            "🆓 <b>Your Plan: Free</b>\n\n"
            "Premium lene ke liye plans dekhein."
        )

        markup = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "💎 View Plans",
                        callback_data="plans",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🔴 Close",
                        callback_data="close",
                    )
                ],
            ]
        )

    return text, markup


@Bot.on_message(
    filters.private & filters.command("myplan")
)
async def myplan_cmd(client, message):

    if (
        message.from_user
        and await is_banned(message.from_user.id)
    ):
        return

    text, markup = await _myplan_text(
        message.from_user.id
    )

    await _show(
        message,
        text,
        markup,
    )


@Bot.on_callback_query(
    filters.regex(r"^myplan$")
)
async def myplan_cb(client, query):

    if await is_banned(query.from_user.id):
        return await query.answer(
            "Access denied.",
            show_alert=True,
        )

    await query.answer()

    text, markup = await _myplan_text(
        query.from_user.id
    )

    await _show(
        query,
        text,
        markup,
    )


# ======================================================================
# BUY FLOW
# ======================================================================

@Bot.on_callback_query(
    filters.regex(r"^buy:(\w+)$")
)
async def buy_cb(client, query):

    if await is_banned(query.from_user.id):
        return await query.answer(
            "Access denied.",
            show_alert=True,
        )

    key = query.matches[0].group(1)

    plan = PLANS.get(key)

    if not plan:
        return await query.answer(
            "Invalid plan",
            show_alert=True,
        )

    await query.answer()

    text = (
        "💳 <b>Payment Details</b>\n\n"
        f"📦 Plan: <b>{plan['name']}</b> "
        f"({plan['days']} Days)\n"
        f"💰 Amount: <b>₹{plan['price']}</b>\n\n"
    )

    if UPI_ID:
        text += (
            f"🇮🇳 UPI: <code>{UPI_ID}</code>\n"
        )

    text += (
        f"🌍 Crypto / other: {OWNER_HANDLE} se contact karein\n"
        f"📌 Modes: {PAYMENT_MODES_TEXT}\n\n"
        "1️⃣ Payment karein\n"
        "2️⃣ <b>I've Paid</b> dabayein aur screenshot bhejein\n"
        "3️⃣ Verify hote hi premium active ho jayega\n\n"
        f"⚠️ <i>{ZERO_REFUND_NOTICE}</i>"
    )

    markup = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "🟢 I've Paid • Send Proof",
                    callback_data=f"paid:{key}",
                )
            ],
            [
                InlineKeyboardButton(
                    "🔙 Back",
                    callback_data="plans",
                )
            ],
        ]
    )

    await _show(
        query,
        text,
        markup,
    )


@Bot.on_callback_query(
    filters.regex(r"^paid:(\w+)$")
)
async def paid_cb(client, query):

    uid = query.from_user.id

    if await is_banned(uid):
        return await query.answer(
            "Access denied.",
            show_alert=True,
        )

    key = query.matches[0].group(1)

    if key not in PLANS:
        return await query.answer(
            "Invalid plan",
            show_alert=True,
        )

    if await is_staff(uid):
        return await query.answer(
            "Staff ko premium ki zaroorat nahi.",
            show_alert=True,
        )

    _pending[uid] = key

    await query.answer()

    await _show(
        query,
        "📸 <b>Ab payment ka screenshot bhejein</b>\n\n"
        "<i>Cancel karne ke liye /cancel likhein.</i>",
        InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "🔴 Close",
                        callback_data="close",
                    )
                ]
            ]
        ),
    )


@Bot.on_message(
    filters.private & filters.command("cancel")
)
async def cancel_cmd(client, message):

    if (
        message.from_user
        and _pending.pop(message.from_user.id, None)
    ):

        await message.reply_text(
            "🚫 <b>Cancelled.</b>",
            quote=False,
        )

    await del_msg(message)


# ======================================================================
# PAYMENT PROOF
# ======================================================================

async def _is_pending(_, __, message) -> bool:

    return (
        bool(message.from_user)
        and message.from_user.id in _pending
    )


pending_filter = filters.create(
    _is_pending,
    name="DarkFlixPending",
)


@Bot.on_message(
    filters.private
    & (filters.photo | filters.document)
    & pending_filter
)
async def got_proof(client, message):

    user = message.from_user

    key = _pending.get(user.id)

    plan = PLANS.get(key or "")

    if not plan:
        return

    request_id = secrets.token_hex(3)

    caption = (
        "💳 <b>New Payment Request</b>\n\n"
        f"👤 {user.mention}\n"
        f"🆔 <code>{user.id}</code>\n"
        f"📦 Plan: <b>{plan['name']}</b> "
        f"({plan['days']} Days)\n"
        f"💰 Amount: <b>₹{plan['price']}</b>"
    )

    markup = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "✅ Approve",
                    callback_data=(
                        f"appr:{user.id}:{key}:{request_id}"
                    ),
                ),
                InlineKeyboardButton(
                    "❌ Reject",
                    callback_data=(
                        f"rej:{user.id}:{request_id}"
                    ),
                ),
            ]
        ]
    )

    # Only Owner + Sudo
    recipients = {
        OWNER_ID,
        *await get_sudo_list(),
    }

    sent_any = False

    for recipient in recipients:

        try:
            await message.copy(
                recipient,
                caption=caption,
                parse_mode=ParseMode.HTML,
                reply_markup=markup,
            )

            sent_any = True

        except Exception as e:
            logger.warning(
                "Proof send failed to %s: %s",
                recipient,
                e,
            )

    if sent_any:

        _pending.pop(user.id, None)

        await message.reply_text(
            "✅ <b>Proof received!</b>\n\n"
            "Verify hote hi aapko message mil jayega.\n"
            f"Support: {OWNER_HANDLE}",
            quote=False,
        )

    else:

        await message.reply_text(
            "❌ <b>Proof deliver nahi ho paya.</b>\n\n"
            "Aapka pending request safe rakha gaya hai.\n"
            f"Please {OWNER_HANDLE} se contact karein.",
            quote=False,
        )


# ======================================================================
# APPROVE / REJECT
# ======================================================================

@Bot.on_callback_query(
    filters.regex(r"^appr:(\d+):(\w+):(\w+)$")
)
async def approve_cb(client, query):

    if not await is_staff(query.from_user.id):
        return await query.answer(
            "Not allowed",
            show_alert=True,
        )

    uid = int(query.matches[0].group(1))
    key = query.matches[0].group(2)
    request_id = query.matches[0].group(3)

    plan = PLANS.get(key)

    if not plan:
        return await query.answer(
            "Invalid plan",
            show_alert=True,
        )

    if request_id in _handled:
        return await query.answer(
            "Ye request pehle hi handle ho chuki hai.",
            show_alert=True,
        )

    try:
        expiry = await add_premium(
            uid,
            plan["days"],
            plan["name"],
        )

    except Exception:
        logger.exception(
            "Premium activation failed for user %s",
            uid,
        )

        return await query.answer(
            "Database error! Dobara try karein.",
            show_alert=True,
        )

    _handled.add(request_id)

    await query.answer(
        "✅ Approved"
    )

    try:
        await query.message.edit_reply_markup(None)
    except Exception:
        pass

    await query.message.reply_text(
        f"✅ <b>Approved</b> by {query.from_user.mention}\n"
        f"📅 Valid till: <b>{fmt_dt(expiry)}</b>"
    )

    try:
        await client.send_message(
            uid,
            "🎉 <b>Premium Activated!</b>\n\n"
            f"📦 Plan: <b>{plan['name']}</b>\n"
            f"📅 Valid till: <b>{fmt_dt(expiry)}</b>\n\n"
            "Thank you for choosing DarkFlix 💎",
        )

    except Exception:
        pass


@Bot.on_callback_query(
    filters.regex(r"^rej:(\d+):(\w+)$")
)
async def reject_cb(client, query):

    if not await is_staff(query.from_user.id):
        return await query.answer(
            "Not allowed",
            show_alert=True,
        )

    uid = int(query.matches[0].group(1))
    request_id = query.matches[0].group(2)

    if request_id in _handled:
        return await query.answer(
            "Ye request pehle hi handle ho chuki hai.",
            show_alert=True,
        )

    _handled.add(request_id)

    await query.answer(
        "❌ Rejected"
    )

    try:
        await query.message.edit_reply_markup(None)
    except Exception:
        pass

    await query.message.reply_text(
        f"❌ <b>Rejected</b> by {query.from_user.mention}"
    )

    try:
        await client.send_message(
            uid,
            "❌ <b>Payment verify nahi ho paya.</b>\n\n"
            f"Agar aapne pay kiya hai to {OWNER_HANDLE} se contact karein.",
        )

    except Exception:
        pass


# ======================================================================
# ABOUT / CLOSE CALLBACKS
# ======================================================================

@Bot.on_callback_query(
    filters.regex(r"^close$")
)
async def close_cb(client, query):

    try:
        await query.message.delete()
    except Exception:
        pass

    await query.answer()


@Bot.on_callback_query(
    filters.regex(r"^about$")
)
async def about_cb(client, query):

    if await is_banned(query.from_user.id):
        return await query.answer(
            "Access denied.",
            show_alert=True,
        )

    await query.answer()

    await _show(
        query,
        "♛ <b>About DarkFlix</b>\n\n"
        "⚡ Powered by Shiva Tiwari\n"
        "📢 Backup: @allhty4ku\n"
        "👑 Owner: @DarkVIPown\n\n"
        "🎬 Movies • Series • File Sharing\n"
        "💎 Premium Access • Fast Delivery",
        InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "🔙 Back to Plans",
                        callback_data="plans",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🔴 Close",
                        callback_data="close",
                    )
                ],
            ]
        ),
    )


# ======================================================================
# RANDOM EMOJI REACTION
# ======================================================================

REACTIONS = [
    "👍",
    "🔥",
    "🥰",
    "👏",
    "😁",
    "🎉",
    "🤩",
    "💯",
    "⚡",
    "😍",
    "🤝",
    "👌",
    "😎",
    "🏆",
    "🫡",
    "🦄",
    "👀",
]


@Bot.on_message(
    filters.private
    & filters.incoming
    & not_command,
    group=1,
)
async def random_react(client, message):

    if not message.from_user:
        return

    try:

        if await is_banned(message.from_user.id):
            return

        await message.react(
            random.choice(REACTIONS)
        )

    except Exception as e:
        logger.debug(
            "DarkFlix reaction skipped: %s",
            e,
        )
