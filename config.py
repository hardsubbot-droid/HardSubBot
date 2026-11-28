import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent

def env_int(name: str, default: int = 0) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
API_ID = env_int("API_ID")
API_HASH = os.getenv("API_HASH", "").strip()
OWNER_ID = env_int("OWNER_ID")
GROUP_ID = env_int("GROUP_ID")
MAX_VIDEO_SIZE = env_int("MAX_VIDEO_SIZE", 2 * 1024**3)
MAX_CONCURRENT_JOBS = max(1, env_int("MAX_CONCURRENT_JOBS", 1))
VIDEO_PRESET = os.getenv("VIDEO_PRESET", "medium").strip()
VIDEO_CRF = env_int("VIDEO_CRF", 23)
VIDEO_CODEC = os.getenv("VIDEO_CODEC", "libx264").strip()
SUBTITLE_FONT = os.getenv("SUBTITLE_FONT", "Noto Sans Arabic").strip()
SUBTITLE_SIZE = env_int("SUBTITLE_SIZE", 24)
SUBTITLE_MARGIN = env_int("SUBTITLE_MARGIN", 35)

# Colab sets SESSION_DIR to Google Drive and TEMP_DIR to /content/HardSubBot/tmp.
SESSION_DIR = Path(os.getenv("SESSION_DIR", str(BASE_DIR / "sessions"))).expanduser()
TEMP_DIR = Path(os.getenv("TEMP_DIR", str(BASE_DIR / "tmp"))).expanduser()
DOWNLOAD_DIR = TEMP_DIR / "downloads"
OUTPUT_DIR = TEMP_DIR / "output"
FONT_DIR = BASE_DIR / "fonts"
for directory in (SESSION_DIR, TEMP_DIR, DOWNLOAD_DIR, OUTPUT_DIR, FONT_DIR):
    directory.mkdir(parents=True, exist_ok=True)
SESSION_PATH = str(SESSION_DIR / "assistant")

def validate_config() -> list[str]:
    missing = [name for name, value in (("BOT_TOKEN", BOT_TOKEN), ("API_ID", API_ID),
              ("API_HASH", API_HASH), ("OWNER_ID", OWNER_ID), ("GROUP_ID", GROUP_ID)) if not value]
    if API_ID < 0 or OWNER_ID < 0 or GROUP_ID == 0:
        missing.append("API_ID, OWNER_ID and GROUP_ID must be valid non-zero IDs")
    if not 0 <= VIDEO_CRF <= 51:
        missing.append("VIDEO_CRF must be between 0 and 51")
    return missing
