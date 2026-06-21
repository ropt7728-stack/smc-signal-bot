# ICT SMART MONEY AI SIGNAL BOT (Bybit) — Async Scanner

Этот проект — асинхронный сканер Smart Money / ICT сигналов для Bybit (USDT perpetual). Бот не открывает сделки автоматически — только анализирует рынок и отправляет сигналы в Telegram.

## Особенности
- Асинхронная архитектура (asyncio, aiohttp)
- Поддержка Bybit Unified API
- Сканирование всех USDT perpetual контрактов
- Таймфреймы: 4H, 1H, 15M, 5M
- Простая реализация SMC/ICT: BOS, CHOCH, FVG, Order Blocks, Liquidity Sweep
- Фильтры: объем, ATR, RR минимум
- Отправка текстовых сигналов и графиков в Telegram
- SQLite локальное хранилище для предотвращения дублей
- Docker + docker-compose

## Требования
- Python 3.12+
- Docker (опционально)

## Установка (локальная)
1. Клонировать репозиторий
2. Создать виртуальное окружение и установить зависимости:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # или .venv\Scripts\activate на Windows
   pip install -r requirements.txt
   ```
3. Создать файл `.env` по образцу `.env.example` и заполнить TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID
4. Запустить:
   ```bash
   python bot.py
   ```

## Запуск в Docker
1. Скопировать `.env.example` → `.env` и заполнить
2. Собрать образ и запустить:
   ```bash
   docker compose up --build -d
   ```

## Структура проекта
- `bot.py` — точка входа
- `scanner.py` — основной сканер и логика отправки
- `smart_money.py` — детекторы SMC / FVG / OB / Liquidity
- `indicators.py` — индикаторы (ATR, MA, RSI, volume)
- `telegram_sender.py` — отправка сообщений и картинок
- `chart_generator.py` — генерация графиков (mplfinance)
- `utils.py` — локальное хранилище сигналов (SQLite), fingerprint
- `config.py` — .env конфигурация

## Как работает сигнал
Бот получает свечи (kline) по таймфреймам, определяет HTF тренд, ищет BOS/CHOCH, FVG, Order Blocks и Liquidity Sweep. Затем формирует entry/stop/tp, считает RR и confidence (score). Сигналы с confidence >= MIN_CONFIDENCE отправляются в Telegram и сохраняются в SQLite (чтобы не слать дубликаты).

## Лицензия
MIT
