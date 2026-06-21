"""
Утилиты: простое async SQLite хранилище сигналов, fingerprint.
"""
import aiosqlite
import asyncio
import json
import os
import hashlib
from datetime import datetime
from config import settings
import logging
logger = logging.getLogger("utils")

DB_INIT_SQL = """
CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT NOT NULL UNIQUE,
    asset TEXT,
    direction TEXT,
    entry REAL,
    stop_loss REAL,
    take_profit TEXT,
    confidence INTEGER,
    score INTEGER,
    payload TEXT,
    created_at TEXT
);
"""

class SignalStore:
    def __init__(self, path: str = None):
        self.path = path or settings.SQLITE_DB
        self._conn: aiosqlite.Connection | None = None
        self._lock = asyncio.Lock()

    async def init(self):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        self._conn = await aiosqlite.connect(self.path)
        await self._conn.execute("PRAGMA journal_mode=WAL;")
        await self._conn.execute(DB_INIT_SQL)
        await self._conn.commit()
        logger.info("Initialized SQLite DB at %s", self.path)

    async def close(self):
        if self._conn:
            await self._conn.close()
            self._conn = None

    async def exists(self, fingerprint: str) -> bool:
        async with self._lock:
            cur = await self._conn.execute("SELECT 1 FROM signals WHERE fingerprint = ? LIMIT 1", (fingerprint,))
            row = await cur.fetchone()
            return row is not None

    async def save(self, fingerprint: str, asset: str, direction: str, entry: float, stop_loss: float, take_profit: list, confidence: int, score: int, payload: dict):
        async with self._lock:
            try:
                await self._conn.execute(
                    "INSERT INTO signals (fingerprint, asset, direction, entry, stop_loss, take_profit, confidence, score, payload, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (fingerprint, asset, direction, entry, stop_loss, json.dumps(take_profit), confidence, score, json.dumps(payload), datetime.utcnow().isoformat()),
                )
                await self._conn.commit()
                logger.info("Saved signal %s %s %s", asset, direction, fingerprint)
            except aiosqlite.IntegrityError:
                logger.info("Signal with fingerprint exists (race): %s", fingerprint)

def make_fingerprint(asset: str, direction: str, entry: float, htf: str, zone: str) -> str:
    s = f"{asset}|{direction}|{htf}|{zone}|{round(entry, 6)}"
    return hashlib.sha256(s.encode()).hexdigest()
