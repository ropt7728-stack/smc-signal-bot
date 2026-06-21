"""
Загрузка конфигурации из .env через python-dotenv.
"""
from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()

@dataclass
class Settings:
    BYBIT_API_KEY: str | None = os.getenv("BYBIT_API_KEY")
    BYBIT_API_SECRET: str | None = os.getenv("BYBIT_API_SECRET")
    TELEGRAM_BOT_TOKEN: str | None = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID: int | None = (int(os.getenv("TELEGRAM_CHAT_ID")) if os.getenv("TELEGRAM_CHAT_ID") else None)
    SCAN_INTERVAL: int = int(os.getenv("SCAN_INTERVAL", "60"))
    MIN_VOLUME_USD: float = float(os.getenv("MIN_VOLUME_USD", "100000"))
    MIN_CONFIDENCE: int = int(os.getenv("MIN_CONFIDENCE", "75"))
    SQLITE_DB: str = os.getenv("SQLITE_DB", "signals.db")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

settings = Settings()
