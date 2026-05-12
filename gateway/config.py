import os
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DBNAME = os.getenv("MONGO_DBNAME", "gateway_db")
CRYPTO_MONGO_DBNAME = os.getenv("CRYPTO_MONGO_DBNAME", "crypto_db")
SECRET_KEY = os.getenv("SECRET_KEY", "change-me")
API_KEY_TTL_DAYS = int(os.getenv("API_KEY_TTL_DAYS", "30"))
