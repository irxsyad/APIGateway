import secrets
from datetime import datetime, timezone, timedelta

import bcrypt
from flask import Blueprint, request, jsonify
from pymongo.errors import DuplicateKeyError

from db import get_db
from config import API_KEY_TTL_DAYS

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def _check_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def _generate_key() -> str:
    return secrets.token_urlsafe(32)


def _create_api_key(db, user_id) -> dict:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=API_KEY_TTL_DAYS)
    doc = {
        "key": _generate_key(),
        "user_id": str(user_id),
        "created_at": now,
        "expires_at": expires_at,
        "is_active": True,
    }
    db.api_keys.insert_one(doc)
    return doc


# ---------------------------------------------------------------------------
# POST /auth/register
# ---------------------------------------------------------------------------
@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400
    if len(password) < 8:
        return jsonify({"error": "password must be at least 8 characters"}), 400

    db = get_db()
    user_doc = {
        "username": username,
        "password": _hash_password(password),
        "created_at": datetime.now(timezone.utc),
    }
    try:
        result = db.users.insert_one(user_doc)
    except DuplicateKeyError:
        return jsonify({"error": "username already exists"}), 409

    api_key_doc = _create_api_key(db, result.inserted_id)

    return jsonify({
        "message": "user registered successfully",
        "username": username,
        "api_key": api_key_doc["key"],
        "expires_at": api_key_doc["expires_at"].isoformat(),
    }), 201


# ---------------------------------------------------------------------------
# POST /auth/login
# ---------------------------------------------------------------------------
@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400

    db = get_db()
    user = db.users.find_one({"username": username})
    if not user or not _check_password(password, user["password"]):
        return jsonify({"error": "invalid credentials"}), 401

    api_key_doc = _create_api_key(db, user["_id"])

    return jsonify({
        "message": "login successful",
        "username": username,
        "api_key": api_key_doc["key"],
        "expires_at": api_key_doc["expires_at"].isoformat(),
    }), 200


# ---------------------------------------------------------------------------
# POST /auth/refresh  — requires a valid X-API-Key header
# ---------------------------------------------------------------------------
@auth_bp.route("/refresh", methods=["POST"])
def refresh():
    api_key = request.headers.get("X-API-Key", "").strip()
    if not api_key:
        return jsonify({"error": "X-API-Key header is required"}), 401

    db = get_db()
    now = datetime.now(timezone.utc)
    old_doc = db.api_keys.find_one({
        "key": api_key,
        "is_active": True,
        "expires_at": {"$gt": now},
    })
    if not old_doc:
        return jsonify({"error": "invalid or expired API key"}), 401

    # Revoke old key and issue a new one
    db.api_keys.update_one({"_id": old_doc["_id"]}, {"$set": {"is_active": False}})
    new_doc = _create_api_key(db, old_doc["user_id"])

    return jsonify({
        "message": "API key refreshed",
        "api_key": new_doc["key"],
        "expires_at": new_doc["expires_at"].isoformat(),
    }), 200


# ---------------------------------------------------------------------------
# POST /auth/revoke  — requires a valid X-API-Key header
# ---------------------------------------------------------------------------
@auth_bp.route("/revoke", methods=["POST"])
def revoke():
    api_key = request.headers.get("X-API-Key", "").strip()
    if not api_key:
        return jsonify({"error": "X-API-Key header is required"}), 401

    db = get_db()
    result = db.api_keys.update_one(
        {"key": api_key, "is_active": True},
        {"$set": {"is_active": False}},
    )
    if result.matched_count == 0:
        return jsonify({"error": "API key not found or already revoked"}), 404

    return jsonify({"message": "API key revoked successfully"}), 200
