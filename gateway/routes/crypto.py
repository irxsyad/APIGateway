import base64
import os
from datetime import datetime, timezone

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from flask import Blueprint, g, jsonify, request

from crypto_db import get_db
from middleware import require_api_key

crypto_bp = Blueprint("crypto", __name__, url_prefix="/crypto")

_KEY_SIZE = 32  # 256 bit


# ── Helpers ──────────────────────────────────────────────────────────────────

def _encrypt(key_bytes: bytes, plaintext: str) -> str:
    nonce = os.urandom(12)
    aesgcm = AESGCM(key_bytes)
    # encrypt() returns ciphertext with 16-byte GCM tag appended
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ciphertext).decode("utf-8")


def _decrypt(key_bytes: bytes, encrypted_b64: str) -> str:
    raw = base64.b64decode(encrypted_b64)
    if len(raw) < 12 + 16:
        raise ValueError("ciphertext too short")
    nonce, ciphertext = raw[:12], raw[12:]
    aesgcm = AESGCM(key_bytes)
    return aesgcm.decrypt(nonce, ciphertext, None).decode("utf-8")


def _insert_log(db, operation: str, user_id: str, username: str,
                input_length: int, output_length: int):
    db.encryption_logs.insert_one({
        "operation": operation,
        "user_id": user_id,
        "username": username,
        "input_length": input_length,
        "output_length": output_length,
        "timestamp": datetime.now(timezone.utc),
    })


# ── Routes ───────────────────────────────────────────────────────────────────

@crypto_bp.route("/generate-key", methods=["POST"])
@require_api_key
def generate_key():
    db = get_db()
    existing = db.user_aes_keys.find_one({"user_id": g.user_id})
    rotated = existing is not None

    key_bytes = os.urandom(_KEY_SIZE)
    now = datetime.now(timezone.utc)

    db.user_aes_keys.replace_one(
        {"user_id": g.user_id},
        {
            "user_id": g.user_id,
            "username": g.username,
            "key_hex": key_bytes.hex(),
            "created_at": now,
        },
        upsert=True,
    )

    return jsonify({
        "message": "AES-256 key rotated" if rotated else "AES-256 key generated",
        "user_id": g.user_id,
        "algorithm": "AES-256-GCM",
        "created_at": now.isoformat(),
    }), 200


@crypto_bp.route("/encrypt", methods=["POST"])
@require_api_key
def encrypt():
    body = request.get_json(silent=True) or {}
    plaintext = body.get("plaintext", "")
    if not plaintext or not isinstance(plaintext, str):
        return jsonify({"error": "plaintext field is required and must be a non-empty string"}), 400

    db = get_db()
    key_doc = db.user_aes_keys.find_one({"user_id": g.user_id})
    if not key_doc:
        return jsonify({"error": "no AES key found — call POST /crypto/generate-key first"}), 409

    key_bytes = bytes.fromhex(key_doc["key_hex"])
    ciphertext_b64 = _encrypt(key_bytes, plaintext)

    _insert_log(db, "encrypt", g.user_id, g.username, len(plaintext), len(ciphertext_b64))

    return jsonify({
        "ciphertext_b64": ciphertext_b64,
        "algorithm": "AES-256-GCM",
        "encrypted_by": g.username,
        "encrypted_at": datetime.now(timezone.utc).isoformat(),
    }), 200


@crypto_bp.route("/decrypt", methods=["POST"])
@require_api_key
def decrypt():
    body = request.get_json(silent=True) or {}
    ciphertext_b64 = body.get("ciphertext_b64", "")
    if not ciphertext_b64 or not isinstance(ciphertext_b64, str):
        return jsonify({"error": "ciphertext_b64 field is required and must be a non-empty string"}), 400

    db = get_db()
    key_doc = db.user_aes_keys.find_one({"user_id": g.user_id})
    if not key_doc:
        return jsonify({"error": "no AES key found — call POST /crypto/generate-key first"}), 409

    key_bytes = bytes.fromhex(key_doc["key_hex"])
    try:
        plaintext = _decrypt(key_bytes, ciphertext_b64)
    except (InvalidTag, Exception):
        return jsonify({"error": "decryption failed — invalid ciphertext or wrong key"}), 400

    _insert_log(db, "decrypt", g.user_id, g.username, len(ciphertext_b64), len(plaintext))

    return jsonify({
        "plaintext": plaintext,
        "decrypted_by": g.username,
        "decrypted_at": datetime.now(timezone.utc).isoformat(),
    }), 200


@crypto_bp.route("/key-status", methods=["GET"])
@require_api_key
def key_status():
    db = get_db()
    doc = db.user_aes_keys.find_one({"user_id": g.user_id})
    if not doc:
        return jsonify({"has_key": False}), 200
    return jsonify({
        "has_key": True,
        "algorithm": "AES-256-GCM",
        "created_at": doc["created_at"].isoformat(),
    }), 200
