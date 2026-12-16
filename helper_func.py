
# (©) Shiva Tiwari | DarkFlix Edition
# Backup: @allhty4ku | Owner: @DarkVIPown

import base64
import re
import asyncio
import logging

from pyrogram import filters
from pyrogram.enums import ChatMemberStatus
from pyrogram.errors.exceptions.bad_request_400 import UserNotParticipant
from pyrogram.errors import FloodWait

from config import (
    FORCE_SUB_CHANNEL,
    FORCE_SUB_CHANNELS,
    ADMINS,
    AUTO_DELETE_TIME,
    AUTO_DEL_SUCCESS_MSG,
)

logger = logging.getLogger(__name__)


# =====================================================================================##
# FORCE SUBSCRIPTION CHECK
# =====================================================================================##

async def is_subscribed(filter, client, update):

    if not getattr(update, "from_user", None):
        return False

    user_id = update.from_user.id

    # Admins are exempt from Force Subscription

    if user_id in ADMINS:
        return True

    # Support both configured Force Sub channels

    channels = FORCE_SUB_CHANNELS or [FORCE_SUB_CHANNEL]

    channels = list(dict.fromkeys(
        channel for channel in channels if channel
    ))

    if not channels:
        return True

    for channel_id in channels:

        try:
            member = await client.get_chat_member(
                chat_id=channel_id,
                user_id=user_id,
            )

            if member.status not in (
                ChatMemberStatus.OWNER,
                ChatMemberStatus.ADMINISTRATOR,
                ChatMemberStatus.MEMBER,
            ):
                return False

        except UserNotParticipant:
            return False

        except FloodWait as e:
            wait_time = getattr(e, "value", None) or getattr(e, "x", 5)
            await asyncio.sleep(wait_time)

            try:
                member = await client.get_chat_member(
                    chat_id=channel_id,
                    user_id=user_id,
                )

                if member.status not in (
                    ChatMemberStatus.OWNER,
                    ChatMemberStatus.ADMINISTRATOR,
                    ChatMemberStatus.MEMBER,
                ):
                    return False

            except Exception as retry_err:
                logger.warning(
                    f"DarkFlix ForceSub retry failed for "
                    f"user {user_id}, channel {channel_id}: {retry_err}"
                )
                return False

        except Exception as e:
            logger.warning(
                f"DarkFlix ForceSub check error for "
                f"user {user_id}, channel {channel_id}: {e}"
            )
            return False

    return True


# =====================================================================================##
# BASE64 ENCODING
# =====================================================================================##

async def encode(string):

    if not isinstance(string, str):
        string = str(string)

    string_bytes = string.encode("utf-8")

    base64_bytes = base64.urlsafe_b64encode(string_bytes)

    base64_string = base64_bytes.decode("ascii").rstrip("=")

    return base64_string


async def decode(base64_string):

    base64_string = str(base64_string).strip()

    # Support old links containing padding

    base64_string = base64_string.rstrip("=")

    # Restore missing padding

    padded_string = (
        base64_string + "=" * (-len(base64_string) % 4)
    )

    try:
        base64_bytes = padded_string.encode("ascii")

        decoded_bytes = base64.b64decode(
            base64_bytes,
            altchars=b"-_",
            validate=True,
        )

        return decoded_bytes.decode("utf-8")

    except (ValueError, UnicodeDecodeError, UnicodeEncodeError) as e:
        logger.warning(f"DarkFlix Base64 decode error: {e}")
        raise ValueError("Invalid or corrupted Base64 data.") from e


# =====================================================================================##
# FLOOD WAIT HANDLER
# =====================================================================================##

async def _handle_flood_wait(error):

    wait_time = (
        getattr(error, "value", None)
        or getattr(error, "x", 5)
    )

    wait_time = max(1, int(wait_time))

    logger.warning(
        f"DarkFlix FloodWait: Sleeping for {wait_time} seconds."
    )

    await asyncio.sleep(wait_time)


# =====================================================================================##
# GET MESSAGES
# =====================================================================================##

async def get_messages(client, message_ids):

    messages = []

    if not message_ids:
        return messages

    # Process messages in batches of 200

    for start in range(0, len(message_ids), 200):

        temb_ids = message_ids[start:start + 200]

        while True:

            try:
                msgs = await client.get_messages(
                    chat_id=client.db_channel.id,
                    message_ids=temb_ids,
                )

                if msgs:

                    if isinstance(msgs, list):
                        messages.extend(
                            msg for msg in msgs if msg is not None
                        )
                    else:
                        messages.append(msgs)

                break

            except FloodWait as e:

                await _handle_flood_wait(e)
                continue

            except Exception as err:

                logger.warning(
                    f"DarkFlix get_messages error: {err}"
                )

                break

    return messages


# =====================================================================================##
# GET MESSAGE ID
# =====================================================================================##

async def get_message_id(client, message):

    # Forwarded Channel Message

    forward_chat = getattr(message, "forward_from_chat", None)

    if forward_chat:

        if forward_chat.id == client.db_channel.id:
            return getattr(message, "forward_from_message_id", 0) or 0

        return 0

    # Forwarded Anonymous User Message

    if getattr(message, "forward_sender_name", None):
        return 0

    # Extract Telegram Links

    text = getattr(message, "text", None)

    if not text:
        text = getattr(message, "caption", None)

    if not text:
        return 0

    pattern = (
        r"(?:https?://)?(?:www\.)?t\.me/"
        r"(?:c/(\d+)/|([A-Za-z0-9_]+)/)(\d+)"
    )

    matches = re.search(pattern, text)

    if not matches:
        return 0

    private_channel_id, public_channel, msg_id = matches.groups()

    try:
        msg_id = int(msg_id)

        if msg_id <= 0:
            return 0

    except (ValueError, TypeError):
        return 0

    # Private Channel Link

    if private_channel_id:

        channel_id = f"-100{private_channel_id}"

        if channel_id == str(client.db_channel.id):
            return msg_id

    # Public Channel Link

    elif public_channel:

        db_username = getattr(
            client.db_channel,
            "username",
            None,
        )

        if db_username:
            db_username = db_username.lstrip("@")

            if public_channel.lower() == db_username.lower():
                return msg_id

    return 0


# =====================================================================================##
# READABLE TIME
# =====================================================================================##

def get_readable_time(seconds: int) -> str:

    seconds = int(seconds)

    if seconds <= 0:
        return "0s"

    days, seconds = divmod(seconds, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)

    time_parts = []

    if days:
        time_parts.append(f"{days}d")

    if hours:
        time_parts.append(f"{hours}h")

    if minutes:
        time_parts.append(f"{minutes}m")

    if seconds:
        time_parts.append(f"{seconds}s")

    return " ".join(time_parts)


# =====================================================================================##
# AUTO DELETE FILES
# =====================================================================================##

async def delete_file(messages, client, process):

    await asyncio.sleep(AUTO_DELETE_TIME)

    all_deleted = True

    for msg in messages:

        try:

            if not getattr(msg, "chat", None):
                all_deleted = False
                continue

            while True:

                try:
                    await client.delete_messages(
                        chat_id=msg.chat.id,
                        message_ids=[msg.id],
                    )

                    break

                except FloodWait as e:

                    await _handle_flood_wait(e)
                    continue

                except Exception as retry_err:

                    logger.warning(
                        f"DarkFlix deletion failed for "
                        f"message {msg.id}: {retry_err}"
                    )

                    all_deleted = False
                    break

        except Exception as e:

            logger.warning(
                f"DarkFlix delete error: {e}"
            )

            all_deleted = False

    # Show success only when all deletions succeeded

    if all_deleted:

        try:
            if process is not None:
                await process.edit_text(
                    AUTO_DEL_SUCCESS_MSG
                )

        except Exception as edit_err:

            logger.warning(
                f"DarkFlix delete notice edit failed: {edit_err}"
            )

    else:

        logger.warning(
            "DarkFlix: Some messages could not be deleted."
        )


# =====================================================================================##
# FILTER REGISTRATION
# =====================================================================================##

subscribed = filters.create(is_subscribed)

# =====================================================================================##
# DARKFLIX UTILS LOADED SUCCESSFULLY
# =====================================================================================##
