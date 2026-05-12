# API Gateway dengan Autentikasi API Key
## Keamanan Komputasi Awan

---

## Latar Belakang

- Aplikasi modern terdiri dari banyak **microservice** yang berdiri sendiri
- Setiap service membutuhkan mekanisme autentikasi untuk memastikan hanya pengguna sah yang dapat mengaksesnya
- Tanpa gateway terpusat, setiap service harus mengimplementasikan autentikasi sendiri-sendiri — tidak efisien dan rawan inkonsistensi
- **Solusi:** API Gateway sebagai titik masuk tunggal (*single entry point*) yang mengelola autentikasi secara terpusat

---

## Gambaran Umum Sistem

Sistem terdiri dari **3 komponen utama** yang berjalan sebagai container Docker:

| Komponen | Teknologi | Port | Fungsi |
|----------|-----------|------|--------|
| **Gateway** | Python Flask | 5000 | Autentikasi, manajemen API key |
| **Frontend** | Nginx + HTML/JS | 8080 | Antarmuka pengguna |
| **Database** | MongoDB 7 | 27017 | Penyimpanan data |

Seluruh komponen terhubung dalam satu **Docker network** bernama `crypto_net`.

---

## Arsitektur Docker Compose

```yaml
services:
  gateway:       # Flask API — port 5000
  frontend:      # Nginx + Static HTML — port 8080
  mongo:         # MongoDB — port 27017

networks:
  crypto_net:
    driver: bridge

volumes:
  mongo_data:    # persistent storage untuk MongoDB
```

- **Bridge network** memungkinkan antar-container berkomunikasi menggunakan nama service sebagai hostname (contoh: `http://gateway:5000`)
- **Volume** `mongo_data` memastikan data MongoDB tidak hilang saat container di-restart
- `restart: unless-stopped` menjamin semua service bangkit otomatis jika terjadi crash

---

## Konfigurasi Docker Compose — Lengkap

```yaml
version: "3.9"

services:
  gateway:
    build: ./gateway
    container_name: api_gateway
    ports:
      - "5000:5000"
    env_file: .env
    environment:
      - MONGO_DBNAME=gateway_db
      - CRYPTO_MONGO_DBNAME=crypto_db
    depends_on:
      - mongo
    networks:
      - crypto_net
    restart: unless-stopped

  frontend:
    build: ./frontend
    container_name: api_gateway_frontend
    ports:
      - "8080:80"
    depends_on:
      - gateway
    networks:
      - crypto_net
    restart: unless-stopped

  mongo:
    image: mongo:7
    container_name: api_gateway_mongo
    ports:
      - "27017:27017"
    volumes:
      - mongo_data:/data/db
    networks:
      - crypto_net
    restart: unless-stopped
```

- `depends_on` mengatur urutan: MongoDB harus siap sebelum Gateway, Gateway harus siap sebelum Frontend
- `env_file` dan `environment` memisahkan konfigurasi sensitif dari kode sumber

---

## Arsitektur Database

Sistem menggunakan **dua database terpisah** dalam satu MongoDB instance:

```
MongoDB
├── gateway_db          ← data autentikasi
│   ├── users           (username, password hash)
│   └── api_keys        (key, user_id, expires_at, is_active)
│
└── crypto_db           ← data layanan enkripsi
    ├── user_aes_keys   (user_id, key_hex)
    └── encryption_logs (operation, timestamp, input/output length)
```

**Alasan pemisahan database:**
- Isolasi data antar layanan (*separation of concerns*)
- Service lain yang diintegrasikan kelak tidak akan mengotori data autentikasi
- Mempermudah audit dan pemeliharaan masing-masing layanan

---

## Alur Kerja Pengguna — Register & Login

### Register

```
Client → POST /auth/register
         {"username": "alice", "password": "alicepass1"}

Gateway:
  1. Validasi input (username tidak kosong, password ≥ 8 karakter)
  2. Hash password dengan bcrypt
  3. Simpan user ke gateway_db.users
  4. Generate API key  →  secrets.token_urlsafe(32)
  5. Simpan API key ke gateway_db.api_keys (TTL 30 hari)
  6. Kembalikan API key ke client

Response → {"api_key": "xK3m...", "expires_at": "..."}
```

### Login

```
Client → POST /auth/login
         {"username": "alice", "password": "alicepass1"}

Gateway:
  1. Cari user di database
  2. Verifikasi password dengan bcrypt.checkpw()
  3. Generate API key baru
  4. Kembalikan API key ke client
```

---

## Manajemen API Key

Setiap API key memiliki properti berikut di database:

```json
{
  "key":        "xK3m9pR...",
  "user_id":    "683abc...",
  "created_at": "2026-05-10T08:00:00Z",
  "expires_at": "2026-06-09T08:00:00Z",
  "is_active":  true
}
```

**Siklus hidup API key:**

```
Generate → Aktif (30 hari) → Expired (otomatis via TTL index MongoDB)
                           → Revoked (manual via POST /auth/revoke)
                           → Refresh (key lama nonaktif, key baru diterbitkan)
```

- **TTL Index MongoDB** secara otomatis menghapus key yang sudah melewati `expires_at`
- `is_active: false` digunakan untuk revoke manual sebelum masa berlaku habis

---

## Endpoint `/validate` — Jantung Integrasi

Endpoint ini adalah kunci utama yang memungkinkan **service lain memverifikasi identitas pengguna** tanpa harus tahu tentang database.

```
GET /validate
X-API-Key: <api_key>
```

**Logika validasi:**

```python
doc = db.api_keys.find_one({
    "key":       api_key,
    "is_active": True,
    "expires_at": {"$gt": datetime.now(timezone.utc)},
})
```

**Response sukses (200):**
```json
{
  "valid":      true,
  "user_id":    "683abc...",
  "username":   "alice",
  "expires_at": "2026-06-09T08:00:00Z"
}
```

**Response gagal (401):**
```json
{
  "valid": false,
  "error": "invalid or expired API key"
}
```

---

## Middleware — Penjaga Setiap Endpoint

`middleware.py` adalah decorator yang melindungi endpoint dari akses tanpa API key yang valid.

```python
def require_api_key(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        api_key = request.headers.get("X-API-Key", "").strip()
        if not api_key:
            return jsonify({"error": "X-API-Key header is required"}), 401

        key_doc = db.api_keys.find_one({
            "key":        api_key,
            "is_active":  True,
            "expires_at": {"$gt": datetime.now(timezone.utc)},
        })
        if not key_doc:
            return jsonify({"error": "invalid or expired API key"}), 401

        g.user_id  = key_doc["user_id"]
        g.username = user["username"]
        return f(*args, **kwargs)
    return decorated
```

**Cara penggunaan pada route:**
```python
@app.route("/crypto/encrypt", methods=["POST"])
@require_api_key          # ← cukup tambahkan decorator ini
def encrypt():
    # g.user_id dan g.username sudah tersedia di sini
    ...
```

---

## Alur Lengkap — Request ke Endpoint Terproteksi

```
┌─────────┐                ┌───────────┐               ┌─────────┐
│ Browser │                │  Gateway  │               │ MongoDB │
└────┬────┘                └─────┬─────┘               └────┬────┘
     │                           │                          │
     │  POST /crypto/encrypt     │                          │
     │  X-API-Key: xK3m...       │                          │
     │──────────────────────────►│                          │
     │                           │  find_one({key, active}) │
     │                           │─────────────────────────►│
     │                           │       key_doc            │
     │                           │◄─────────────────────────│
     │                           │                          │
     │                           │  [Middleware OK]         │
     │                           │  g.user_id = "683abc"    │
     │                           │                          │
     │                           │  find AES key milik user │
     │                           │─────────────────────────►│
     │                           │       key_hex            │
     │                           │◄─────────────────────────│
     │                           │                          │
     │                           │  AES-256-GCM encrypt     │
     │                           │  insert encryption_log   │
     │                           │─────────────────────────►│
     │   {"ciphertext_b64": ...} │                          │
     │◄──────────────────────────│                          │
```

---

## Frontend — Nginx sebagai Reverse Proxy

Frontend melayani halaman HTML statis **sekaligus** meneruskan request API ke gateway, sehingga browser tidak perlu tahu ada backend di port lain.

```nginx
# nginx.conf
location /api/gateway/ {
    proxy_pass http://gateway:5000/;
}

location /api/crypto/ {
    proxy_pass http://gateway:5000/crypto/;
}
```

**Manfaat pola ini:**
- Browser hanya berkomunikasi ke satu port (8080) — tidak ada masalah CORS
- Gateway tidak perlu diekspos langsung ke internet
- URL API dari sisi frontend menjadi konsisten: `/api/gateway/auth/login`, bukan `http://localhost:5000/auth/login`

---

## Ringkasan Endpoint API

| Method | Endpoint | Auth | Fungsi |
|--------|----------|------|--------|
| GET | `/health` | Tidak | Status gateway |
| POST | `/auth/register` | Tidak | Daftar user baru + dapat API key |
| POST | `/auth/login` | Tidak | Login + dapat API key baru |
| POST | `/auth/refresh` | X-API-Key | Perbarui API key |
| POST | `/auth/revoke` | X-API-Key | Nonaktifkan API key |
| GET | `/validate` | X-API-Key | Validasi key (untuk service lain) |
| POST | `/crypto/generate-key` | X-API-Key | Generate kunci AES-256 |
| POST | `/crypto/encrypt` | X-API-Key | Enkripsi teks (AES-256-GCM) |
| POST | `/crypto/decrypt` | X-API-Key | Dekripsi teks |
| GET | `/crypto/key-status` | X-API-Key | Cek status kunci AES milik user |

---

## Keamanan yang Diterapkan

| Aspek | Implementasi |
|-------|-------------|
| Password storage | `bcrypt` — hash + salt, tidak disimpan plaintext |
| API key | `secrets.token_urlsafe(32)` — 256-bit secure random |
| Key expiry | TTL index MongoDB, otomatis expired setelah 30 hari |
| Enkripsi data | AES-256-GCM — authenticated encryption (ciphertext + integrity tag) |
| Transport | Nginx reverse proxy memisahkan frontend dari backend |
| Database isolation | Dua database terpisah: `gateway_db` dan `crypto_db` |

---

## Cara Menjalankan Sistem

```bash
# 1. Salin template environment
cp .env.example .env
# Edit .env, isi SECRET_KEY dengan string acak

# 2. Build dan jalankan semua container
docker-compose up --build

# 3. Akses aplikasi
#    GUI      → http://localhost:8080
#    API      → http://localhost:5000
#    MongoDB  → localhost:27017
```

**Menambahkan service baru ke dalam ekosistem:**
1. Buat folder service baru dengan `Dockerfile` dan `middleware.py`
2. Di `middleware.py`, panggil `GET http://gateway:5000/validate` untuk autentikasi
3. Daftarkan service di `docker-compose.yml` dengan network `crypto_net`
4. Jalankan ulang dengan `docker-compose up --build`

---

## Kesimpulan

- **API Gateway** memisahkan tanggung jawab autentikasi dari logika bisnis masing-masing service
- **Docker Compose** menyatukan seluruh komponen dalam satu jaringan terisolasi yang mudah dijalankan dengan satu perintah
- **Endpoint `/validate`** menjadi kontrak integrasi yang memungkinkan service baru bergabung tanpa mengubah kode gateway
- **Pemisahan database** per service memastikan isolasi data dan kemudahan pengelolaan jangka panjang
- Sistem ini dapat **diperluas** dengan menambahkan service baru (signing, rating, logging, dll.) tanpa menyentuh kode gateway yang sudah ada
