"""
Отправка сообщений и графиков в Telegram.
"""
import logging
from telegram import Bot
from telegram.constants import ParseMode
import os
from config import settings

logger = logging.getLogger("telegram_sender")

_bot: Bot | None = None

def get_bot() -> Bot:
    global _bot
    if _bot is None:
        if not settings.TELEGRAM_BOT_TOKEN:
            raise RuntimeError("TELEGRAM_BOT_TOKEN not set")
        _bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)
    return _bot

async def send_signal_text(chat_id: int, text: str):
    bot = get_bot()
    try:
        await bot.send_message(chat_id=chat_id, text=text, parse_mode=ParseMode.HTML)
        logger.info("Sent telegram message to %s", chat_id)
    except Exception as e:
        logger.exception("Failed to send telegram text: %s", e)

async def send_chart(chat_id: int, chart_path: str, caption: str = ""):
    bot = get_bot()
    try:
        with open(chart_path, "rb") as f:
            await bot.send_photo(chat_id=chat_id, photo=f, caption=caption)
        logger.info("Sent chart %s to %s", chart_path, chat_id)
    except Exception as e:
        logger.exception("Failed to send chart: %s", e)
