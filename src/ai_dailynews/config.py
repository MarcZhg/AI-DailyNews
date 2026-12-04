import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv


load_dotenv(override=True)


ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("AI_DAILYNEWS_DATA_DIR", ROOT_DIR / "data"))
ARCHIVE_FILE = DATA_DIR / "daily_archives.json"


FLUX_RSS = [
    "https://www.lemonde.fr/rss/une.xml",
]
USER_AGENT = "AI-DailyNews/1.0 (lecteur RSS personnel)"
RETENTION = timedelta(hours=26)


MODEL_NAME = "gpt-5.4-nano"


MAX_CONCURRENT_SEARCHES = 2
MAX_SOURCES = 2
MIN_CHARS = 600
MAX_CHARS = 4000


EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
EMAIL_SMTP_SERVER = os.getenv("EMAIL_SMTP_SERVER")
EMAIL_APP_PASSWORD = os.getenv("EMAIL_APP_PASSWORD")
USE_EMAIL = bool(EMAIL_ADDRESS and EMAIL_SMTP_SERVER and EMAIL_APP_PASSWORD)
