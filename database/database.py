
# (©) CodeXBotz | Upgraded by DarkFlix Edition
# Shiva Tiwari | @DarkVIPown | @allhty4ku

import asyncio
import logging
import threading
from datetime import datetime, timedelta

import pymongo
from pymongo import ReturnDocument

from config import DB_URI, DB_NAME, FORCE_SUB_CHANNELS

log = logging.getLogger(__name__)

# ======================================================================
# DATABASE CONNECTION
# ======================================================================

dbclient = pymongo.MongoClient(
    DB_URI,
    serverSelectionTimeoutMS=10000,
    connectTimeoutMS=10000,
)

database = dbclient[DB_NAME]

user_data = database["users"]
sudo_data = database["sudo"]
fsub_data = database["fsub"]
premium_data = database["premium"]
ban_data = database["banned"]
settings_data = database["settings"]

# Premium updates ko same process mein race condition se bachata hai.
_premium_lock = threading.Lock()


def _now() -> datetime:
    """Naive UTC datetime, MongoDB ke default datetime format ke compatible."""
    return datetime.now().astimezone().astimezone(
        __import__("datetime").timezone.utc
    ).replace(tzinfo=None)


async def _run(func, *args, **kwargs):
    """Blocking PyMongo operations ko background thread mein run karo."""
    return await asyncio.to_thread(func, *args, **kwargs)


# ======================================================================
# FIRST RUN / CONFIG FORCE SUB SEEDING
# ======================================================================

def _seed_fsub() -> None:
    """
    Config ke force-sub channels ko database mein seed karta hai.
    Existing dynamic channels ko delete ya overwrite nahi karta.
    """
    try:
        for channel in FORCE_SUB_CHANNELS:
            if not channel:
                continue

            fsub_data.update_one(
                {"_id": int(channel)},
                {"$setOnInsert": {"added_at": _now()}},
                upsert=True,
            )

        settings_data.update_one(
            {"_id": "fsub_seeded"},
            {"$set": {"done": True}},
            upsert=True,
        )

        log.info("Force-sub channel seeding completed.")

    except Exception:
        log.exception("Force-sub channel seeding failed.")


_seed_fsub()


# ======================================================================
# USERS
# ======================================================================

async def present_user(user_id: int) -> bool:
    return bool(
        await _run(user_data.find_one, {"_id": int(user_id)})
    )


async def add_user(user_id: int):
    await _run(
        user_data.update_one,
        {"_id": int(user_id)},
        {"$setOnInsert": {"joined": _now()}},
        True,
    )


async def full_userbase() -> list[int]:
    docs = await _run(
        lambda: list(user_data.find({}, {"_id": 1}))
    )
    return [doc["_id"] for doc in docs]


async def del_user(user_id: int):
    await _run(
        user_data.delete_one,
        {"_id": int(user_id)}
    )


async def total_users() -> int:
    return await _run(user_data.count_documents, {})


# ======================================================================
# SUDO
# ======================================================================

async def add_sudo(user_id: int) -> bool:
    """True = naya sudo add hua, False = pehle se present tha."""
    result = await _run(
        sudo_data.update_one,
        {"_id": int(user_id)},
        {"$setOnInsert": {"added_at": _now()}},
        True,
    )
    return result.upserted_id is not None


async def del_sudo(user_id: int) -> bool:
    result = await _run(
        sudo_data.delete_one,
        {"_id": int(user_id)}
    )
    return result.deleted_count > 0


async def is_sudo(user_id: int) -> bool:
    return bool(
        await _run(sudo_data.find_one, {"_id": int(user_id)})
    )


async def get_sudo_list() -> list[int]:
    docs = await _run(
        lambda: list(sudo_data.find({}, {"_id": 1}))
    )
    return [doc["_id"] for doc in docs]


# ======================================================================
# FORCE SUB - DYNAMIC CHANNEL MANAGEMENT
# ======================================================================

async def add_fsub(channel_id: int) -> bool:
    """Dynamic force-sub channel add karo."""
    result = await _run(
        fsub_data.update_one,
        {"_id": int(channel_id)},
        {"$setOnInsert": {"added_at": _now()}},
        True,
    )
    return result.upserted_id is not None


async def del_fsub(channel_id: int) -> bool:
    """Dynamic force-sub channel remove karo."""
    result = await _run(
        fsub_data.delete_one,
        {"_id": int(channel_id)}
    )
    return result.deleted_count > 0


async def get_fsub_list() -> list[int]:
    """Database ke saare active force-sub channel IDs."""
    docs = await _run(
        lambda: list(fsub_data.find({}, {"_id": 1}))
    )
    return [doc["_id"] for doc in docs]


# ======================================================================
# BAN / UNBAN
# ======================================================================

async def ban_user(user_id: int, reason: str = "") -> bool:
    result = await _run(
        ban_data.update_one,
        {"_id": int(user_id)},
        {
            "$set": {
                "reason": str(reason),
                "banned_at": _now(),
            }
        },
        True,
    )
    return result.upserted_id is not None


async def unban_user(user_id: int) -> bool:
    result = await _run(
        ban_data.delete_one,
        {"_id": int(user_id)}
    )
    return result.deleted_count > 0


async def is_banned(user_id: int) -> bool:
    return bool(
        await _run(ban_data.find_one, {"_id": int(user_id)})
    )


async def get_ban_list() -> list[dict]:
    return await _run(
        lambda: list(ban_data.find())
    )


# ======================================================================
# PREMIUM
# ======================================================================

def _add_premium_sync(
    user_id: int,
    days: int,
    plan: str,
) -> datetime:
    """Premium add/extend operation."""
    if days <= 0:
        raise ValueError("Premium days must be greater than zero.")

    user_id = int(user_id)
    base = _now()

    with _premium_lock:
        doc = premium_data.find_one({"_id": user_id})

        # Existing active premium ki expiry se extension.
        if doc:
            old_expiry = doc.get("expiry")

            if isinstance(old_expiry, datetime) and old_expiry > base:
                base = old_expiry

        expiry = base + timedelta(days=days)

        premium_data.update_one(
            {"_id": user_id},
            {
                "$set": {
                    "expiry": expiry,
                    "plan": str(plan),
                    "reminded": False,
                },
                "$setOnInsert": {
                    "since": _now(),
                },
            },
            upsert=True,
        )

    return expiry


async def add_premium(
    user_id: int,
    days: int,
    plan: str = "Premium",
) -> datetime:
    """Premium add/extend karo aur expiry datetime return karo."""
    return await _run(
        _add_premium_sync,
        user_id,
        days,
        plan,
    )


async def remove_premium(user_id: int) -> bool:
    result = await _run(
        premium_data.delete_one,
        {"_id": int(user_id)}
    )
    return result.deleted_count > 0


async def get_premium(user_id: int) -> dict | None:
    """Active premium data return karo, expired ho toh None."""
    doc = await _run(
        premium_data.find_one,
        {"_id": int(user_id)}
    )

    if (
        doc
        and isinstance(doc.get("expiry"), datetime)
        and doc["expiry"] > _now()
    ):
        return doc

    return None


async def is_premium(user_id: int) -> bool:
    return (await get_premium(user_id)) is not None


async def get_premium_list() -> list[dict]:
    now = _now()

    return await _run(
        lambda: list(
            premium_data.find(
                {"expiry": {"$gt": now}}
            ).sort("expiry", pymongo.ASCENDING)
        )
    )


async def premium_ids() -> list[int]:
    docs = await get_premium_list()
    return [doc["_id"] for doc in docs]


# ======================================================================
# EXPIRED PREMIUM CLEANUP
# ======================================================================

def _pop_expired_sync() -> list[int]:
    now = _now()

    docs = list(
        premium_data.find(
            {"expiry": {"$lte": now}},
            {"_id": 1},
        )
    )

    ids = [doc["_id"] for doc in docs]

    if ids:
        premium_data.delete_many(
            {
                "_id": {"$in": ids},
                "expiry": {"$lte": now},
            }
        )

    return ids


async def pop_expired_premium() -> list[int]:
    """Expired premium users remove karke unki IDs return karo."""
    return await _run(_pop_expired_sync)


# ======================================================================
# PREMIUM EXPIRY REMINDERS
# ======================================================================

def _expiring_soon_sync(
    hours: int,
) -> list[tuple[int, datetime]]:
    """
    Agle `hours` mein expire hone wale premium users.
    Atomic claim se duplicate reminders ka risk kam hota hai.
    """
    if hours <= 0:
        return []

    now = _now()
    limit = now + timedelta(hours=hours)

    candidates = list(
        premium_data.find(
            {
                "expiry": {
                    "$gt": now,
                    "$lte": limit,
                },
                "reminded": {"$ne": True},
            },
            {"_id": 1},
        )
    )

    results = []

    for candidate in candidates:
        claimed = premium_data.find_one_and_update(
            {
                "_id": candidate["_id"],
                "expiry": {
                    "$gt": now,
                    "$lte": limit,
                },
                "reminded": {"$ne": True},
            },
            {
                "$set": {
                    "reminded": True,
                }
            },
            projection={
                "_id": 1,
                "expiry": 1,
            },
            return_document=ReturnDocument.AFTER,
        )

        if claimed:
            results.append(
                (claimed["_id"], claimed["expiry"])
            )

    return results


async def pop_expiring_soon(
    hours: int = 24,
) -> list[tuple[int, datetime]]:
    """
    Jinki premium given hours mein expire hogi,
    unki IDs aur expiry return karo.
    Reminder ek baar claim hota hai.
    """
    return await _run(
        _expiring_soon_sync,
        int(hours),
    )


# ======================================================================
# PREMIUM REMINDER RETRY SUPPORT
# ======================================================================

async def reset_premium_reminder(user_id: int) -> bool:
    """
    Telegram reminder send fail ho toh is function ko call karke
    reminder dobara eligible bana sakte ho.
    """
    result = await _run(
        premium_data.update_one,
        {
            "_id": int(user_id),
            "expiry": {"$gt": _now()},
        },
        {
            "$set": {
                "reminded": False,
            }
        },
    )

    return result.modified_count > 0
