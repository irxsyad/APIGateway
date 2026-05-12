# Gateway Service

## Gambaran Umum

Service `gateway` adalah inti dari proyek API Gateway ini. Dibangun dengan **Flask 3.1**, service ini bertugas sebagai pintu masuk tunggal (*single entry point*) untuk semua layanan. Ia menangani autentikasi pengguna, pengelolaan API key, dan layanan enkripsi/dekripsi berbasis AES-256-GCM.

---

## Tech Stack

| Komponen | Versi | Fungsi |
|---|---|---|
| Flask | 3.1.0 | Web framework Python |
| PyMongo | 4.10.1 | Driver MongoDB |
| bcrypt | 4.2.1 | Hash password |
| cryptography | 42.0.8 | Enkripsi AES-256-GCM |
| python-dotenv | 1.1.0 | Membaca environment variable dari `.env` |

---

## Struktur File

```
gateway/
├── app.py            # Entry point Flask, registrasi blueprint
├── config.py         # Konfigurasi dari env vars
├── db.py             # Koneksi dan index MongoDB (gateway_db)
├── crypto_db.py      # Koneksi dan index MongoDB (crypto_db)
├── middleware.py     # Decorator require_api_key
├── requirements.txt
├── Dockerfile
└── routes/
    ├── auth.py       # Blueprint /auth
    ├── validate.py   # Blueprint /validate
    └── crypto.py     # Blueprint /crypto
```

---

## Konfigurasi (Environment Variables)

| Variable | Default | Keterangan |
|---|---|---|
| `MONGO_URI` | `mongodb://localhost:27017` | URI koneksi MongoDB |
| `MONGO_DBNAME` | `gateway_db` | Database untuk user & API key |
| `CRYPTO_MONGO_DBNAME` | `crypto_db` | Database untuk data kriptografi |
| `SECRET_KEY` | `change-me` | Secret key Flask |
| `API_KEY_TTL_DAYS` | `30` | Masa berlaku API key (hari) |

---

## Database

Service ini menggunakan **dua database MongoDB** yang terpisah:

### `gateway_db` — Autentikasi

**Collection `users`**
```json
{
  "_id": ObjectId,
  "username": "string (unique)",
  "password": "bcrypt hash",
  "created_at": ISODate
}
```

**Collection `api_keys`**
```json
{
  "_id": ObjectId,
  "key": "string (unique)",
  "user_id": "string",
  "created_at": ISODate,
  "expires_at": ISODate,
  "is_active": true
}
```

Index yang dibuat otomatis:
- `users.username` — unique index
- `api_keys.key` — unique index
- `api_keys.user_id` — index untuk lookup per user
- `api_keys.expires_at` — **TTL index** (`expireAfterSeconds=0`): MongoDB otomatis menghapus dokumen saat `expires_at` terlewati

### `crypto_db` — Kriptografi

**Collection `user_aes_keys`**
```json
{
  "user_id": "string (unique)",
  "username": "string",
  "key_hex": "AES-256 key dalam format hex (64 karakter)",
  "created_at": ISODate
}
```

**Collection `encryption_logs`**
```json
{
  "operation": "encrypt | decrypt",
  "user_id": "string",
  "username": "string",
  "input_length": 123,
  "output_length": 200,
  "timestamp": ISODate
}
```

---

## Endpoints

### `GET /health`
Health check, tidak butuh autentikasi.

**Response:**
```json
{ "status": "ok" }
```

---

### `/auth` — Manajemen Pengguna & API Key

#### `POST /auth/register`
Daftarkan user baru dan langsung mendapatkan API key.

**Request Body:**
```json
{ "username": "alice", "password": "secret123" }
```

**Response `201`:**
```json
{
  "message": "user registered successfully",
  "username": "alice",
  "api_key": "token_urlsafe_32_chars",
  "expires_at": "2026-06-11T10:00:00+00:00"
}
```

**Validasi:**
- `username` dan `password` wajib diisi
- `password` minimal 8 karakter
- `username` harus unik (409 jika sudah ada)

---

#### `POST /auth/login`
Login dan dapatkan API key baru.

**Request Body:**
```json
{ "username": "alice", "password": "secret123" }
```

**Response `200`:**
```json
{
  "message": "login successful",
  "username": "alice",
  "api_key": "token_urlsafe_32_chars",
  "expires_at": "2026-06-11T10:00:00+00:00"
}
```

Setiap login menghasilkan API key **baru** yang disimpan di collection `api_keys`. Key lama tetap valid sampai habis masa berlakunya atau di-revoke.

---

#### `POST /auth/refresh`
Tukar API key yang masih aktif dengan key baru. Key lama langsung dinonaktifkan (`is_active: false`).

**Header:** `X-API-Key: <api_key>`

**Response `200`:**
```json
{
  "message": "API key refreshed",
  "api_key": "new_token",
  "expires_at": "2026-06-11T10:00:00+00:00"
}
```

---

#### `POST /auth/revoke`
Nonaktifkan API key secara permanen.

**Header:** `X-API-Key: <api_key>`

**Response `200`:**
```json
{ "message": "API key revoked successfully" }
```

---

### `GET /validate`
Endpoint untuk layanan *downstream* memvalidasi API key. Jika valid, mengembalikan informasi user.

**Header:** `X-API-Key: <api_key>`

**Response `200` (valid):**
```json
{
  "valid": true,
  "user_id": "...",
  "username": "alice",
  "expires_at": "2026-06-11T10:00:00+00:00"
}
```

**Response `401` (tidak valid / expired):**
```json
{ "valid": false, "error": "invalid or expired API key" }
```

Validasi dilakukan dengan mengecek tiga kondisi sekaligus:
1. `key` cocok di collection `api_keys`
2. `is_active` bernilai `true`
3. `expires_at` lebih besar dari waktu sekarang

---

### `/crypto` — Enkripsi AES-256-GCM

Semua endpoint `/crypto` membutuhkan header `X-API-Key` yang valid (diproses oleh middleware `require_api_key`).

#### `POST /crypto/generate-key`
Generate atau rotasi kunci AES-256 untuk user yang sedang login. Satu user hanya memiliki satu kunci aktif — jika sudah ada, kunci lama diganti (*upsert*).

**Header:** `X-API-Key: <api_key>`

**Response `200`:**
```json
{
  "message": "AES-256 key generated",
  "user_id": "...",
  "algorithm": "AES-256-GCM",
  "created_at": "2026-05-12T10:00:00+00:00"
}
```

> Kunci disimpan dalam format hex di collection `user_aes_keys` dan **tidak pernah dikembalikan ke client** setelah di-generate.

---

#### `POST /crypto/encrypt`
Enkripsi teks menggunakan kunci AES-256-GCM milik user.

**Header:** `X-API-Key: <api_key>`

**Request Body:**
```json
{ "plaintext": "data rahasia saya" }
```

**Response `200`:**
```json
{
  "ciphertext_b64": "base64_encoded_nonce+ciphertext+tag",
  "algorithm": "AES-256-GCM",
  "encrypted_by": "alice",
  "encrypted_at": "2026-05-12T10:00:00+00:00"
}
```

Format `ciphertext_b64` = Base64(`nonce[12 byte]` + `ciphertext` + `GCM tag[16 byte]`).

---

#### `POST /crypto/decrypt`
Dekripsi ciphertext yang sebelumnya dienkripsi oleh user yang sama.

**Header:** `X-API-Key: <api_key>`

**Request Body:**
```json
{ "ciphertext_b64": "base64_encoded_string" }
```

**Response `200`:**
```json
{
  "plaintext": "data rahasia saya",
  "decrypted_by": "alice",
  "decrypted_at": "2026-05-12T10:00:00+00:00"
}
```

---

#### `GET /crypto/key-status`
Cek apakah user sudah memiliki kunci AES atau belum.

**Header:** `X-API-Key: <api_key>`

**Response `200`:**
```json
{
  "has_key": true,
  "algorithm": "AES-256-GCM",
  "created_at": "2026-05-12T10:00:00+00:00"
}
```

---

## Middleware

`middleware.py` menyediakan decorator `@require_api_key` yang digunakan oleh semua route `/crypto`. Cara kerjanya:

1. Ambil nilai header `X-API-Key`
2. Query ke `api_keys` collection: key harus ada, `is_active=True`, dan `expires_at > now`
3. Jika valid, simpan `user_id` dan `username` ke `flask.g` agar bisa diakses di dalam route handler
4. Jika tidak valid, langsung return `401`

---

## Docker

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 5000
CMD ["python", "app.py"]
```

Di `docker-compose.yml`, service `gateway` dikonfigurasi:
- Port `5000:5000` (host:container)
- Terhubung ke network `crypto_net` bersama `mongo` dan `frontend`
- `depends_on: mongo` — container MongoDB harus jalan duluan
- `restart: unless-stopped` — otomatis restart jika crash

---

## Alur Penggunaan Tipikal

```
1. POST /auth/register  →  dapat API key
2. POST /crypto/generate-key  →  buat kunci AES
3. POST /crypto/encrypt  →  enkripsi data
4. POST /crypto/decrypt  →  dekripsi data
5. POST /auth/refresh  →  perbarui API key sebelum expired
6. POST /auth/revoke  →  nonaktifkan API key
```

Layanan downstream cukup memanggil `GET /validate` dengan header `X-API-Key` untuk memverifikasi identitas pengguna tanpa perlu mengakses database secara langsung.
