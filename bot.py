#!/usr/bin/env python3
"""
Главный модуль: запускает сканер и петлю asyncio.
"""
import asyncio
import logging
from scanner import Scanner
from config import settings

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("bot")

async def main():
    logger.info("Starting ICT/SMC Signal Scanner")
    scanner = Scanner()
    try:
        await scanner.start()
        while True:
            await asyncio.sleep(3600)
    except asyncio.CancelledError:
        logger.info("Shutdown requested")
    except Exception as e:
        logger.exception("Unhandled exception in main: %s", e)
    finally:
        await scanner.stop()
        logger.info("Scanner stopped")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("KeyboardInterrupt received, exiting")
