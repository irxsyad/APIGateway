from datetime import datetime, timezone

from flask import Blueprint, request, jsonify

from db import get_db

validate_bp = Blueprint("validate", __name__, url_prefix="/validate")


@validate_bp.route("", methods=["GET"])
def validate_key():
    """
    Downstream services call this endpoint to verify an API key.
    Pass the key via the X-API-Key header.
    Returns 200 with user info on success, 401 on failure.
    """
    api_key = request.headers.get("X-API-Key", "").strip()
    if not api_key:
        return jsonify({"valid": False, "error": "X-API-Key header is required"}), 401

    db = get_db()
    now = datetime.now(timezone.utc)
    doc = db.api_keys.find_one({
        "key": api_key,
        "is_active": True,
        "expires_at": {"$gt": now},
    })
    if not doc:
        return jsonify({"valid": False, "error": "invalid or expired API key"}), 401

    from bson import ObjectId
    try:
        user = db.users.find_one({"_id": ObjectId(doc["user_id"])})
    except Exception:
        user = None

    return jsonify({
        "valid": True,
        "user_id": doc["user_id"],
        "username": user["username"] if user else None,
        "expires_at": doc["expires_at"].isoformat(),
    }), 200
