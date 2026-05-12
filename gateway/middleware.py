from datetime import datetime, timezone
from functools import wraps

from bson import ObjectId
from flask import g, jsonify, request

from db import get_db


def require_api_key(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        api_key = request.headers.get("X-API-Key", "").strip()
        if not api_key:
            return jsonify({"error": "X-API-Key header is required"}), 401

        db = get_db()
        now = datetime.now(timezone.utc)
        key_doc = db.api_keys.find_one({
            "key": api_key,
            "is_active": True,
            "expires_at": {"$gt": now},
        })
        if not key_doc:
            return jsonify({"error": "invalid or expired API key"}), 401

        try:
            user = db.users.find_one({"_id": ObjectId(key_doc["user_id"])})
        except Exception:
            user = None

        g.user_id = key_doc["user_id"]
        g.username = user["username"] if user else "unknown"
        return f(*args, **kwargs)

    return decorated
