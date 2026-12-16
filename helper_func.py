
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
    OWNER_ID,
    AUTO_DELETE_TIME,
    AUTO_DEL_SUCCESS_MSG,
)

from database.database import get_fsub_list

logger = logging.getLogger(__name__)


# =====================================================================================
# COMMON HELPERS
# =====================================================================================

def _flood_wait_seconds(error):
    value = (
        getattr(error, "value", None)
        or getattr(error, "x", 5)
    )

    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return 5


async def _handle_flood_wait(error):
    wait_time = _flood_wait_seconds(error)

    logger.warning(
        "DarkFlix FloodWait: sleeping for %s seconds.",
        wait_time,
    )

    await asyncio.sleep(wait_time)


# =====================================================================================
# FORCE SUBSCRIPTION CHECK
# =====================================================================================

async def is_subscribed(filter, client, update):

    user = getattr(update, "from_user", None)

    if not user:
        return False

    user_id = user.id

    # Owner and configured admins are exempt.
    if user_id == OWNER_ID or user_id in ADMINS:
        return True

    # Get configured channels.
    channels = list(FORCE_SUB_CHANNELS or [])

    if FORCE_SUB_CHANNEL:
        channels.append(FORCE_SUB_CHANNEL)

    # Get dynamically added database channels.
    try:
        db_channels = await get_fsub_list() or []
        channels.extend(db_channels)

    except Exception:
        logger.exception(
            "DarkFlix: Could not load dynamic Force Sub channels."
        )

    # Remove duplicates and empty values.
    unique_channels = []

    for channel in channels:
        try:
            channel = int(channel)
            if channel and channel not in unique_channels:
                unique_channels.append(channel)
        except (TypeError, ValueError):
            continue

    if not unique_channels:
        return True

    # Verify membership in every channel.
    for channel_id in unique_channels:

        for attempt in range(2):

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

                break

            except UserNotParticipant:
                return False

            except FloodWait as error:
                if attempt == 0:
                    await _handle_flood_wait(error)
                    continue

                logger.warning(
                    "DarkFlix ForceSub FloodWait retry failed: "
                    "user=%s channel=%s",
                    user_id,
                    channel_id,
                )
                return False

            except Exception:
                logger.exception(
                    "DarkFlix ForceSub check failed: "
                    "user=%s channel=%s",
                    user_id,
                    channel_id,
                )
                return False

    return True


# =====================================================================================
# BASE64 ENCODING
# =====================================================================================

async def encode(string):

    if not isinstance(string, str):
        string = str(string)

    string_bytes = string.encode("utf-8")

    base64_bytes = base64.urlsafe_b64encode(
        string_bytes
    )

    return base64_bytes.decode("ascii").rstrip("=")


async def decode(base64_string):

    if not isinstance(base64_string, str):
        base64_string = str(base64_string)

    base64_string = base64_string.strip().rstrip("=")

    if not base64_string:
        raise ValueError("Empty Base64 data.")

    # URL-safe Base64 padding restoration.
    padded_string = (
        base64_string
        + "=" * (-len(base64_string) % 4)
    )

    try:
        base64_bytes = padded_string.encode("ascii")

        decoded_bytes = base64.b64decode(
            base64_bytes,
            altchars=b"-_",
            validate=True,
        )

        return decoded_bytes.decode("utf-8")

    except (
        ValueError,
        UnicodeDecodeError,
        UnicodeEncodeError,
    ) as error:

        logger.warning(
            "DarkFlix Base64 decode error: %s",
            error,
        )

        raise ValueError(
            "Invalid or corrupted Base64 data."
        ) from error


# =====================================================================================
# GET MESSAGES
# =====================================================================================

async def get_messages(client, message_ids):

    messages = []

    if not message_ids:
        return messages

    db_channel = getattr(client, "db_channel", None)

    if not db_channel:
        logger.error(
            "DarkFlix: Database channel is not initialized."
        )
        return messages

    # Process in batches of 200.
    for start in range(0, len(message_ids), 200):

        batch_ids = message_ids[start:start + 200]

        while True:

            try:
                result = await client.get_messages(
                    chat_id=db_channel.id,
                    message_ids=batch_ids,
                )

                if result:

                    if isinstance(result, list):
                        messages.extend(
                            msg for msg in result
                            if msg is not None
                        )

                    else:
                        messages.append(result)

                break

            except FloodWait as error:
                await _handle_flood_wait(error)

            except asyncio.CancelledError:
                raise

            except Exception as error:

                logger.exception(
                    "DarkFlix get_messages failed: %s",
                    error,
                )

                break

    return messages


# =====================================================================================
# GET MESSAGE ID
# =====================================================================================

async def get_message_id(client, message):

    db_channel = getattr(client, "db_channel", None)

    if not db_channel:
        return 0

    # Forwarded channel message.
    forward_chat = getattr(
        message,
        "forward_from_chat",
        None,
    )

    if forward_chat:

        if forward_chat.id == db_channel.id:
            return (
                getattr(
                    message,
                    "forward_from_message_id",
                    0,
                )
                or 0
            )

        return 0

    # Anonymous forwarded message.
    if getattr(message, "forward_sender_name", None):
        return 0

    # Extract text or caption.
    text = (
        getattr(message, "text", None)
        or getattr(message, "caption", None)
    )

    if not text:
        return 0

    pattern = (
        r"(?:https?://)?(?:www\.)?t\.me/"
        r"(?:c/(\d+)/|([A-Za-z0-9_]+)/)(\d+)"
    )

    match = re.search(pattern, text)

    if not match:
        return 0

    private_channel_id, public_channel, msg_id = (
        match.groups()
    )

    try:
        msg_id = int(msg_id)

        if msg_id <= 0:
            return 0

    except (ValueError, TypeError):
        return 0

    # Private channel link.
    if private_channel_id:

        channel_id = f"-100{private_channel_id}"

        if channel_id == str(db_channel.id):
            return msg_id

    # Public channel link.
    elif public_channel:

        db_username = getattr(
            db_channel,
            "username",
            None,
        )

        if db_username:

            db_username = db_username.lstrip("@")

            if public_channel.lower() == db_username.lower():
                return msg_id

    return 0


# =====================================================================================
# READABLE TIME
# =====================================================================================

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


# =====================================================================================
# AUTO DELETE FILES
# =====================================================================================

async def delete_file(messages, client, process):

    try:
        delay = max(0, int(AUTO_DELETE_TIME or 0))
    except (TypeError, ValueError):
        delay = 0

    await asyncio.sleep(delay)

    all_deleted = True

    for msg in messages:

        try:
            chat = getattr(msg, "chat", None)
            msg_id = getattr(msg, "id", None)

            if not chat or not msg_id:
                all_deleted = False
                continue

            while True:

                try:
                    await client.delete_messages(
                        chat_id=chat.id,
                        message_ids=[msg_id],
                    )

                    break

                except FloodWait as error:
                    await _handle_flood_wait(error)

                except asyncio.CancelledError:
                    raise

                except Exception as error:

                    logger.warning(
                        "DarkFlix deletion failed for "
                        "message %s: %s",
                        msg_id,
                        error,
                    )

                    all_deleted = False
                    break

        except asyncio.CancelledError:
            raise

        except Exception as error:

            logger.exception(
                "DarkFlix delete error: %s",
                error,
            )

            all_deleted = False

    # Show success only when every deletion succeeded.
    if all_deleted and process is not None:

        try:
            await process.edit_text(
                AUTO_DEL_SUCCESS_MSG
            )

        except Exception as error:

            logger.warning(
                "DarkFlix delete notice edit failed: %s",
                error,
            )

    elif not all_deleted:

        logger.warning(
            "DarkFlix: Some messages could not be deleted."
        )


# =====================================================================================
# FILTER REGISTRATION
# =====================================================================================

subscribed = filters.create(is_subscribed)


# =====================================================================================
# DARKFLIX UTILS LOADED SUCCESSFULLY
# =====================================================================================

logger.info(
    "DarkFlix helper functions loaded successfully."
)
