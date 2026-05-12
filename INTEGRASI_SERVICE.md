# Tutorial Integrasi Service dengan API Gateway

## Daftar Isi

1. [Gambaran Umum](#1-gambaran-umum)
2. [Menjalankan API Gateway](#2-menjalankan-api-gateway)
3. [Endpoint API Gateway](#3-endpoint-api-gateway)
4. [Cara Kerja Autentikasi](#4-cara-kerja-autentikasi)
5. [Membuat Service Baru](#5-membuat-service-baru)
6. [Mendaftarkan Service ke Docker Compose](#6-mendaftarkan-service-ke-docker-compose)
7. [Contoh Lengkap: Rating Service](#7-contoh-lengkap-rating-service)
8. [Uji Coba End-to-End](#8-uji-coba-end-to-end)

---

## 1. Gambaran Umum

API Gateway ini berfungsi sebagai pintu masuk terpusat yang mengelola **autentikasi pengguna** dan **penerbitan API key**. Setiap service yang kamu buat tidak perlu mengelola user/password sendiri — cukup delegasikan validasi ke gateway.

```
User/Client
    │
    │  X-API-Key: <api_key>
    ▼
[Service Kamu :500X]
    │
    │  GET /validate  (X-API-Key: <api_key>)
    ▼
[API Gateway :5000]  ──►  [MongoDB]
    │
    │  {"valid": true, "user_id": "...", "username": "..."}
    ▼
[Service Kamu] ──► proses request
```

**Yang disediakan gateway:**
- Registrasi dan login user
- Penerbitan API key (masa aktif 30 hari)
- Endpoint `/validate` untuk memverifikasi API key dari service lain

---

## 2. Menjalankan API Gateway

**Prasyarat:** Docker Desktop sudah terinstall.

```bash
# 1. Salin file konfigurasi environment
cp .env.example .env

# 2. Isi SECRET_KEY di .env dengan string acak yang panjang
#    Contoh: openssl rand -hex 32

# 3. Jalankan semua service
docker-compose up --build
```

Setelah berhasil, service yang berjalan:

| Service   | URL                    | Keterangan          |
|-----------|------------------------|---------------------|
| Gateway   | http://localhost:5000  | API utama           |
| Frontend  | http://localhost:8080  | GUI web             |
| MongoDB   | localhost:27017        | Database            |

---

## 3. Endpoint API Gateway

### 3.1 Health Check

```
GET /health
```

**Response:**
```json
{"status": "ok"}
```

---

### 3.2 Registrasi User

```
POST /auth/register
Content-Type: application/json
```

**Request body:**
```json
{
  "username": "alice",
  "password": "alicepass1"
}
```

**Response 201:**
```json
{
  "message": "user registered successfully",
  "username": "alice",
  "api_key": "xK3m...",
  "expires_at": "2026-06-09T10:00:00+00:00"
}
```

> Simpan `api_key` — ini yang digunakan untuk mengakses semua service.

---

### 3.3 Login

```
POST /auth/login
Content-Type: application/json
```

**Request body:**
```json
{
  "username": "alice",
  "password": "alicepass1"
}
```

**Response 200:**
```json
{
  "message": "login successful",
  "username": "alice",
  "api_key": "xK3m...",
  "expires_at": "2026-06-09T10:00:00+00:00"
}
```

---

### 3.4 Refresh API Key

```
POST /auth/refresh
X-API-Key: <api_key_lama>
```

Key lama akan dinonaktifkan dan key baru diterbitkan.

**Response 200:**
```json
{
  "message": "API key refreshed",
  "api_key": "yP9z...",
  "expires_at": "2026-06-09T10:05:00+00:00"
}
```

---

### 3.5 Revoke API Key

```
POST /auth/revoke
X-API-Key: <api_key>
```

**Response 200:**
```json
{"message": "API key revoked successfully"}
```

---

### 3.6 Validasi API Key *(dipakai oleh service kamu)*

```
GET /validate
X-API-Key: <api_key>
```

**Response 200 (valid):**
```json
{
  "valid": true,
  "user_id": "683a...",
  "username": "alice",
  "expires_at": "2026-06-09T10:00:00+00:00"
}
```

**Response 401 (tidak valid / expired):**
```json
{
  "valid": false,
  "error": "invalid or expired API key"
}
```

---

## 4. Cara Kerja Autentikasi

Alur autentikasi di setiap service baru:

```
1. Client kirim request ke service kamu
   Header: X-API-Key: <api_key>

2. Service kamu panggil:
   GET http://gateway:5000/validate
   Header: X-API-Key: <api_key>

3. Jika gateway return 200:
   → Lanjutkan proses request
   → Gunakan user_id dan username dari response

4. Jika gateway return 401:
   → Tolak request dengan 401
```

> **Catatan penting:** Di dalam jaringan Docker, gateway dapat diakses via hostname `gateway` bukan `localhost`. URL yang digunakan: `http://gateway:5000/validate`

---

## 5. Membuat Service Baru

### 5.1 Struktur Folder

Buat folder service kamu di direktori yang sama dengan `docker-compose.yml`:

```
API gateway/
├── docker-compose.yml
├── gateway/
├── frontend/
└── nama-service-kamu/       ← buat folder ini
    ├── Dockerfile
    ├── requirements.txt
    ├── app.py
    ├── config.py
    ├── db.py                ← opsional, jika butuh database
    ├── middleware.py
    └── routes/
        ├── __init__.py
        └── nama_route.py
```

---

### 5.2 Dockerfile

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "app.py"]
```

---

### 5.3 requirements.txt

```
flask==3.1.0
pymongo==4.10.1
python-dotenv==1.1.0
requests==2.32.3
```

Tambahkan library lain sesuai kebutuhan service kamu.

---

### 5.4 config.py

```python
import os
from dotenv import load_dotenv

load_dotenv()

MONGO_URI         = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MY_SERVICE_DBNAME = os.getenv("MY_SERVICE_DBNAME", "my_service_db")
GATEWAY_VALIDATE_URL = os.getenv("GATEWAY_VALIDATE_URL", "http://gateway:5000/validate")
SERVICE_PORT      = int(os.getenv("SERVICE_PORT", "5001"))
```

---

### 5.5 middleware.py

File ini bertugas memvalidasi API key ke gateway. **Copy persis** kode ini ke service kamu:

```python
import requests
from functools import wraps
from flask import request, jsonify, g
from config import GATEWAY_VALIDATE_URL

GATEWAY_TIMEOUT_SECONDS = 5


def require_api_key(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        api_key = request.headers.get("X-API-Key", "").strip()
        if not api_key:
            return jsonify({"error": "X-API-Key header is required"}), 401

        try:
            resp = requests.get(
                GATEWAY_VALIDATE_URL,
                headers={"X-API-Key": api_key},
                timeout=GATEWAY_TIMEOUT_SECONDS,
            )
        except requests.exceptions.ConnectionError:
            return jsonify({"error": "authentication service unreachable"}), 503
        except requests.exceptions.Timeout:
            return jsonify({"error": "authentication service timed out"}), 504

        if resp.status_code != 200:
            return jsonify({"error": resp.json().get("error", "invalid API key")}), 401

        data = resp.json()
        g.user_id  = data["user_id"]
        g.username = data["username"]

        return f(*args, **kwargs)

    return decorated
```

---

### 5.6 db.py *(opsional, jika service butuh database)*

Setiap service **harus menggunakan database-nya sendiri** — jangan pakai `gateway_db`.

```python
from pymongo import MongoClient, ASCENDING
from config import MONGO_URI, MY_SERVICE_DBNAME

_client = None
_db     = None


def get_db():
    global _client, _db
    if _db is None:
        _client = MongoClient(MONGO_URI)
        _db     = _client[MY_SERVICE_DBNAME]
        _ensure_indexes(_db)
    return _db


def _ensure_indexes(db):
    # Tambahkan index sesuai kebutuhan collection kamu
    db.my_collection.create_index([("user_id", ASCENDING)])
```

---

### 5.7 routes/\_\_init\_\_.py

```python
# kosongkan file ini
```

---

### 5.8 routes/nama_route.py

Contoh route dengan proteksi API key:

```python
from flask import Blueprint, jsonify, request, g
from middleware import require_api_key
from db import get_db

my_bp = Blueprint("my_service", __name__, url_prefix="/my-service")


@my_bp.route("/hello", methods=["GET"])
@require_api_key
def hello():
    # g.user_id dan g.username sudah tersedia setelah @require_api_key
    return jsonify({
        "message": f"Hello, {g.username}!",
        "user_id": g.user_id,
    }), 200


@my_bp.route("/data", methods=["POST"])
@require_api_key
def create_data():
    body = request.get_json(silent=True) or {}
    # ...proses bisnis kamu...
    db = get_db()
    db.my_collection.insert_one({
        "user_id":  g.user_id,
        "username": g.username,
        "payload":  body.get("data"),
    })
    return jsonify({"message": "data saved"}), 201
```

---

### 5.9 app.py

```python
from flask import Flask, jsonify
from routes.nama_route import my_bp
from config import SERVICE_PORT

app = Flask(__name__)
app.register_blueprint(my_bp)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=SERVICE_PORT, debug=False)
```

---

## 6. Mendaftarkan Service ke Docker Compose

Buka `docker-compose.yml` dan tambahkan blok berikut di bagian `services:`:

```yaml
  nama-service-kamu:
    build: ./nama-service-kamu
    container_name: nama_service_kamu
    ports:
      - "5001:5001"          # ganti port jika bentrok
    env_file: [.env]
    environment:
      - GATEWAY_VALIDATE_URL=http://gateway:5000/validate
      - MY_SERVICE_DBNAME=nama_service_db
      - SERVICE_PORT=5001
    depends_on:
      - mongo
      - gateway
    networks:
      - crypto_net
    restart: unless-stopped
```

> **Aturan port:** Gateway = 5000, pilih port lain yang belum terpakai (5001, 5002, 5003, ...).

Setelah menambahkan, jalankan ulang:

```bash
docker-compose up --build nama-service-kamu
```

---

## 7. Contoh Lengkap: Rating Service

Contoh service sederhana yang memungkinkan user memberikan rating (1–5 bintang).

**File: `rating-service/routes/rating.py`**
```python
from datetime import datetime, timezone
from flask import Blueprint, jsonify, request, g
from middleware import require_api_key
from db import get_db

rating_bp = Blueprint("rating", __name__, url_prefix="/rating")


@rating_bp.route("/submit", methods=["POST"])
@require_api_key
def submit_rating():
    body  = request.get_json(silent=True) or {}
    score = body.get("score")
    note  = body.get("note", "")

    if score not in [1, 2, 3, 4, 5]:
        return jsonify({"error": "score must be an integer between 1 and 5"}), 400

    db = get_db()
    db.ratings.insert_one({
        "user_id":   g.user_id,
        "username":  g.username,
        "score":     score,
        "note":      note,
        "timestamp": datetime.now(timezone.utc),
    })

    return jsonify({
        "message": "rating submitted",
        "score":   score,
        "by":      g.username,
    }), 201


@rating_bp.route("/list", methods=["GET"])
@require_api_key
def list_ratings():
    db   = get_db()
    docs = list(db.ratings.find(
        {"user_id": g.user_id},
        {"_id": 0, "score": 1, "note": 1, "timestamp": 1}
    ))
    return jsonify({"ratings": docs, "count": len(docs)}), 200
```

**Tambahkan di `docker-compose.yml`:**
```yaml
  rating-service:
    build: ./rating-service
    container_name: rating_service
    ports:
      - "5001:5001"
    env_file: [.env]
    environment:
      - GATEWAY_VALIDATE_URL=http://gateway:5000/validate
      - MY_SERVICE_DBNAME=rating_db
      - SERVICE_PORT=5001
    depends_on: [mongo, gateway]
    networks: [crypto_net]
    restart: unless-stopped
```

---

## 8. Uji Coba End-to-End

```bash
# 1. Jalankan semua service
docker-compose up --build

# 2. Daftar user baru
curl -X POST http://localhost:5000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "alicepass1"}'
# Simpan api_key dari response → API_KEY

# 3. Health check gateway
curl http://localhost:5000/health

# 4. Health check service kamu
curl http://localhost:5001/health

# 5. Panggil endpoint yang dilindungi API key
curl http://localhost:5001/rating/submit \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <API_KEY>" \
  -d '{"score": 5, "note": "Excellent!"}'

# 6. Lihat data
curl http://localhost:5001/rating/list \
  -H "X-API-Key: <API_KEY>"

# 7. Coba tanpa API key (harus ditolak)
curl http://localhost:5001/rating/list
# → {"error": "X-API-Key header is required"}

# 8. Cek data di MongoDB
docker exec -it api_gateway_mongo mongosh rating_db \
  --eval 'db.ratings.find().pretty()'
```

---

## Ringkasan Aturan Integrasi

| Hal | Ketentuan |
|-----|-----------|
| Validasi user | Selalu panggil `GET http://gateway:5000/validate` |
| Header | Kirim `X-API-Key` dari client ke service, lalu teruskan ke `/validate` |
| Identitas user | Gunakan `g.user_id` dan `g.username` setelah middleware berjalan |
| Database | Buat database sendiri, **jangan pakai** `gateway_db` |
| Network Docker | Semua service wajib join `crypto_net` |
| Port | Gateway = 5000; service baru pilih port yang belum terpakai |
| `depends_on` | Selalu tambahkan `mongo` dan `gateway` |
