"""MongoDB Atlas: the only module that imports pymongo (issue #1).

Test the connection:  uv run python -m know_your_corner.db
"""

from functools import cache

from pymongo import MongoClient

from know_your_corner import config


@cache
def client() -> MongoClient:
    if not config.MONGO_URI:
        raise RuntimeError("MONGO_URI is not set. Add it to .env.")
    return MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=5000)


if __name__ == "__main__":
    client().admin.command("ping")
    print("MongoDB connection ok")
