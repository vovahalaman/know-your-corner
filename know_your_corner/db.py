"""MongoDB Atlas: the only module that imports pymongo (issue #1).

Test the connection:  uv run python -m know_your_corner.db
"""

from collections.abc import Sequence
from datetime import datetime, timezone
from functools import cache
from typing import Any

from pymongo import MongoClient, ReturnDocument
from pymongo.collection import Collection
from pymongo.errors import PyMongoError

from know_your_corner import config

KEEP = 365 * 24 * 60 * 60  # seconds. The privacy page promises this: change both

Error = (PyMongoError, RuntimeError)  # what callers catch; RuntimeError means MONGO_URI is not set


@cache
def client() -> MongoClient:
    if not config.MONGO_URI:
        raise RuntimeError("MONGO_URI is not set. Add it to .env.")
    return MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=5000)


@cache
def _expiring(name: str) -> Collection:
    """A collection where MongoDB deletes a document KEEP seconds after its updated_at."""
    collection = client()["know_your_corner"][name]
    collection.create_index("updated_at", expireAfterSeconds=KEEP)
    return collection


def _chats() -> Collection:
    return _expiring("chats")


# Every query filters on user_id, so a user can only reach their own chats.
def save_turn(user_id: str, chat_id: str, question: str, answer: str, places: Sequence[dict[str, Any]] = (),
              checked_contract: bool = False, new: bool = True) -> bool:
    """checked_contract: the answer had a contract report. Only that fact is saved, never the report.

    new: create the chat if it doesn't exist. False for later turns: a missing chat was deleted while the answer
    was being written, and stays deleted. Returns False then.
    """
    now = datetime.now(timezone.utc)
    reply = ({"role": "assistant", "content": answer} | ({"places": list(places)} if places else {})
             | ({"checked_contract": True} if checked_contract else {}))
    saved = _chats().update_one(
        {"_id": chat_id, "user_id": user_id},
        {
            "$push": {"messages": {"$each": [{"role": "user", "content": question}, reply]}},
            "$set": {"updated_at": now},
            "$setOnInsert": {"title": " ".join(question.split())[:40]},
        },
        upsert=new,
    )
    for collection in (_shortlists(), _users()):  # still in use, so their 12 months start again
        collection.update_one({"_id": user_id}, {"$set": {"updated_at": now}})
    return bool(saved.matched_count or saved.upserted_id)


def list_chats(user_id: str) -> list[dict[str, Any]]:
    return list(_chats().find({"user_id": user_id}, {"title": 1}).sort("updated_at", -1).limit(50))


def load_chat(user_id: str, chat_id: str) -> list[dict[str, str]]:
    chat = _chats().find_one({"_id": chat_id, "user_id": user_id})
    return chat["messages"] if chat else []


def delete_chat(user_id: str, chat_id: str) -> bool:
    """True if it was this user's chat."""
    return _chats().delete_one({"_id": chat_id, "user_id": user_id}).deleted_count > 0


# Shortlists: one document per user, {"_id": user_id, "items": {neighborhood_id: {"name", "note"?}}}.
def _shortlists() -> Collection:
    return _expiring("shortlists")


def save_to_shortlist(user_id: str, neighborhood_id: str, name: str, note: str | None) -> None:
    item = f"items.{neighborhood_id}"
    fields = {f"{item}.name": name, "updated_at": datetime.now(timezone.utc)} | ({f"{item}.note": note} if note else {})  # no note: keep the old one
    _shortlists().update_one({"_id": user_id}, {"$set": fields}, upsert=True)


def get_shortlist(user_id: str) -> dict[str, dict[str, str]]:
    doc = _shortlists().find_one({"_id": user_id}) or {}
    return doc.get("items", {})


def remove_from_shortlist(user_id: str, neighborhood_id: str) -> bool:
    """True if it was on the list."""
    return _shortlists().update_one({"_id": user_id}, {"$unset": {f"items.{neighborhood_id}": ""}}).modified_count > 0


# What the agent remembers: one document per user, {"_id": user_id, "campus"?, "budget"?, "lifestyle"?}.
def _users() -> Collection:
    return _expiring("users")


def get_profile(user_id: str) -> dict[str, Any]:
    return _users().find_one({"_id": user_id}, {"_id": 0, "updated_at": 0}) or {}


def update_profile(user_id: str, fields: dict[str, Any]) -> None:
    _users().update_one({"_id": user_id}, {"$set": fields | {"updated_at": datetime.now(timezone.utc)}}, upsert=True)


def forget_profile(user_id: str, fields: list[str]) -> None:
    _users().update_one({"_id": user_id}, {"$unset": dict.fromkeys(fields, "")})


# The user's right to a copy of their data, and to have it deleted.
def export_user(user_id: str) -> dict[str, Any]:
    chats = _chats().find({"user_id": user_id}, {"_id": 0, "user_id": 0}).sort("updated_at", -1)
    return {"chats": list(chats), "saved_places": list(get_shortlist(user_id).values()), "remembered": get_profile(user_id)}


def delete_user(user_id: str) -> list[str]:
    """Returns the ids of the deleted chats. The daily counter stays its two days, or deleting would reset the limit."""
    chat_ids = [chat["_id"] for chat in _chats().find({"user_id": user_id}, {"_id": 1})]
    _chats().delete_many({"user_id": user_id})
    for collection in (_shortlists(), _users()):
        collection.delete_one({"_id": user_id})
    return chat_ids


# Questions per day: {"_id": "2026-12-31 <who>", "day", "count"}. MongoDB deletes each one after two days.
@cache
def _usage() -> Collection:
    usage = client()["know_your_corner"]["usage"]
    usage.create_index("day", expireAfterSeconds=2 * 24 * 60 * 60)
    return usage


def count_question(who: str) -> int:
    """Adds one question for today and returns how many that makes."""
    day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return _usage().find_one_and_update(
        {"_id": f"{day:%Y-%m-%d} {who}"}, {"$inc": {"count": 1}, "$set": {"day": day}},
        upsert=True, return_document=ReturnDocument.AFTER,
    )["count"]


if __name__ == "__main__":
    client().admin.command("ping")
    print("MongoDB connection ok")
