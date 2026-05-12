from pymongo import MongoClient, ASCENDING, DESCENDING
from config import MONGO_URI, CRYPTO_MONGO_DBNAME

_client = None
_db = None


def get_db():
    global _client, _db
    if _db is None:
        _client = MongoClient(MONGO_URI)
        _db = _client[CRYPTO_MONGO_DBNAME]
        _ensure_indexes(_db)
    return _db


def _ensure_indexes(db):
    db.user_aes_keys.create_index([("user_id", ASCENDING)], unique=True)
    db.encryption_logs.create_index([("user_id", ASCENDING), ("timestamp", DESCENDING)])
