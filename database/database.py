# (©) CodeXBotz | Upgraded by DarkFlix Edition (Shiva Tiwari | @DarkVIPown | @allhty4ku)

import asyncio
import logging
from datetime import datetime, timedelta

import pymongo

from config import DB_URI, DB_NAME, FORCE_SUB_CHANNELS

log = logging.getLogger(__name__)

dbclient = pymongo.MongoClient(DB_URI)
database = dbclient[DB_NAME]

user_data = database["users"]
sudo_data = database["sudo"]
fsub_data = database["fsub"]
premium_data = database["premium"]
ban_data = database["banned"]
settings_data = database["settings"]


def _now() -> datetime:
    """Naive UTC time (MongoDB naive datetime ke saath match karta hai)."""
    return datetime.utcnow()


async def _run(func, *args, **kwargs):
    """Sync pymongo call ko thread me chalao taaki bot hang na ho."""
    return await asyncio.to_thread(func, *args, **kwargs)


# ======================================================================
# FIRST RUN: config ke force sub channels DB me ek baar seed honge
# ======================================================================
def _seed_fsub() -> None:
    try:
        if settings_data.find_one({"_id": "fsub_seeded"}):
            return
        for ch in FORCE_SUB_CHANNELS:
            fsub_data.update_one(
                {"_id": int(ch)},
                {"$setOnInsert": {"added_at": _now()}},
                upsert=True,
            )
        settings_data.update_one(
            {"_id": "fsub_seeded"}, {"$set": {"done": True}}, upsert=True
        )
    except Exception as e:
        log.warning("fsub seed failed: %s", e)


_seed_fsub()


# ======================================================================
# USERS (purane functions same naam se)
# ======================================================================
async def present_user(user_id: int) -> bool:
    return bool(await _run(user_data.find_one, {"_id": user_id}))


async def add_user(user_id: int):
    await _run(
        user_data.update_one,
        {"_id": user_id},
        {"$setOnInsert": {"joined": _now()}},
        True,
    )


async def full_userbase() -> list[int]:
    docs = await _run(lambda: list(user_data.find({}, {"_id": 1})))
    return [d["_id"] for d in docs]


async def del_user(user_id: int):
    await _run(user_data.delete_one, {"_id": user_id})


async def total_users() -> int:
    return await _run(user_data.count_documents, {})


# ======================================================================
# SUDO
# ======================================================================
async def add_sudo(user_id: int) -> bool:
    """True = naya add hua, False = pehle se tha."""
    res = await _run(
        sudo_data.update_one,
        {"_id": user_id},
        {"$setOnInsert": {"added_at": _now()}},
        True,
    )
    return res.upserted_id is not None


async def del_sudo(user_id: int) -> bool:
    res = await _run(sudo_data.delete_one, {"_id": user_id})
    return res.deleted_count > 0


async def is_sudo(user_id: int) -> bool:
    return bool(await _run(sudo_data.find_one, {"_id": user_id}))


async def get_sudo_list() -> list[int]:
    docs = await _run(lambda: list(sudo_data.find({}, {"_id": 1})))
    return [d["_id"] for d in docs]


# ======================================================================
# FORCE SUB (dynamic, sudo se add/remove)
# ======================================================================
async def add_fsub(channel_id: int) -> bool:
    res = await _run(
        fsub_data.update_one,
        {"_id": int(channel_id)},
        {"$setOnInsert": {"added_at": _now()}},
        True,
    )
    return res.upserted_id is not None


async def del_fsub(channel_id: int) -> bool:
    res = await _run(fsub_data.delete_one, {"_id": int(channel_id)})
    return res.deleted_count > 0


async def get_fsub_list() -> list[int]:
    docs = await _run(lambda: list(fsub_data.find({}, {"_id": 1})))
    return [d["_id"] for d in docs]


# ======================================================================
# BAN / UNBAN
# ======================================================================
async def ban_user(user_id: int, reason: str = "") -> bool:
    res = await _run(
        ban_data.update_one,
        {"_id": user_id},
        {"$set": {"reason": reason, "banned_at": _now()}},
        True,
    )
    return res.upserted_id is not None


async def unban_user(user_id: int) -> bool:
    res = await _run(ban_data.delete_one, {"_id": user_id})
    return res.deleted_count > 0


async def is_banned(user_id: int) -> bool:
    return bool(await _run(ban_data.find_one, {"_id": user_id}))


async def get_ban_list() -> list[dict]:
    return await _run(lambda: list(ban_data.find()))


# ======================================================================
# PREMIUM
# ======================================================================
def _add_premium_sync(user_id: int, days: int, plan: str) -> datetime:
    doc = premium_data.find_one({"_id": user_id})
    base = _now()
    # Agar already active hai to purani expiry me jodo
    if doc and doc.get("expiry") and doc["expiry"] > base:
        base = doc["expiry"]
    expiry = base + timedelta(days=days)
    premium_data.update_one(
        {"_id": user_id},
        {
            "$set": {"expiry": expiry, "plan": plan, "reminded": False},
            "$setOnInsert": {"since": _now()},
        },
        upsert=True,
    )
    return expiry


async def add_premium(user_id: int, days: int, plan: str = "Premium") -> datetime:
    """Premium add/extend karo. Naya expiry datetime (UTC) return hota hai."""
    return await _run(_add_premium_sync, user_id, days, plan)


async def remove_premium(user_id: int) -> bool:
    res = await _run(premium_data.delete_one, {"_id": user_id})
    return res.deleted_count > 0


async def get_premium(user_id: int) -> dict | None:
    """Active premium ka data, warna None."""
    doc = await _run(premium_data.find_one, {"_id": user_id})
    if doc and doc.get("expiry") and doc["expiry"] > _now():
        return doc
    return None


async def is_premium(user_id: int) -> bool:
    return (await get_premium(user_id)) is not None


async def get_premium_list() -> list[dict]:
    return await _run(
        lambda: list(premium_data.find({"expiry": {"$gt": _now()}}).sort("expiry", 1))
    )


async def premium_ids() -> list[int]:
    docs = await get_premium_list()
    return [d["_id"] for d in docs]


def _pop_expired_sync() -> list[int]:
    docs = list(premium_data.find({"expiry": {"$lte": _now()}}, {"_id": 1}))
    ids = [d["_id"] for d in docs]
    if ids:
        premium_data.delete_many({"_id": {"$in": ids}})
    return ids


async def pop_expired_premium() -> list[int]:
    """Expire ho chuke users ko hata ke unki IDs return karta hai (notice bhejne ke liye)."""
    return await _run(_pop_expired_sync)


def _expiring_soon_sync(hours: int) -> list[tuple[int, datetime]]:
    limit = _now() + timedelta(hours=hours)
    docs = list(
        premium_data.find(
            {"expiry": {"$gt": _now(), "$lte": limit}, "reminded": {"$ne": True}}
        )
    )
    out = []
    for d in docs:
        premium_data.update_one({"_id": d["_id"]}, {"$set": {"reminded": True}})
        out.append((d["_id"], d["expiry"]))
    return out


async def pop_expiring_soon(hours: int = 24) -> list[tuple[int, datetime]]:
    """Jinki premium `hours` ghante me khatam hogi (sirf ek baar reminder ke liye)."""
    return await _run(_expiring_soon_sync, hours)
