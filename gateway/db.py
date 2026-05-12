from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import OperationFailure
from config import MONGO_URI, MONGO_DBNAME


_client = None
_db = None


def get_db():
    global _client, _db
    if _db is None:
        _client = MongoClient(MONGO_URI)
        _db = _client[MONGO_DBNAME]
        _ensure_indexes(_db)
    return _db


def _ensure_indexes(db):
    db.users.create_index([("username", ASCENDING)], unique=True)
    db.api_keys.create_index([("key", ASCENDING)], unique=True)
    db.api_keys.create_index([("user_id", ASCENDING)])
    try:
        db.api_keys.create_index(
            [("expires_at", ASCENDING)],
            expireAfterSeconds=0,
            name="api_key_ttl",
        )
    except OperationFailure:
        pass  # index already exists with different options — managed manually

