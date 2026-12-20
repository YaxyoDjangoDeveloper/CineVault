import os
from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

VOLUME_NAME = os.getenv("RAILWAY_VOLUME_MOUNT_PATH")

DATABASE_URL = f"sqlite:///{VOLUME_NAME}/cinevault.db"
UPLOAD_FOLDER = f"{VOLUME_NAME}/uploads"
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB
