"""
Главный сканер: получает список USDT perpetual контрактов и отправляет сигналы.
"""
import asyncio
import logging
from config import settings
import aiohttp
import pandas as pd
import numpy as np
from datetime import datetime
from smart_money import (
    detect_bos_choch, find_fvg, find_order_blocks,
    detect_liquidity_sweep, confirm_volume, confirm_open_interest, compute_rr
)
from indicators import add_indicators, is_trending_bull, is_trending_bear
from telegram_sender import send_signal_text, send_chart
from chart_generator import generate_chart
from utils import SignalStore, make_fingerprint
import time

logger = logging.getLogger("scanner")

class BybitHTTP:
    def __init__(self, session: aiohttp.ClientSession):
        self.session = session

    async def fetch_instruments(self) -> list:
        url = "https://api.bybit.com/v5/public/symbols"
        async with self.session.get(url) as resp:
            j = await resp.json()
            if j.get("retCode", 0) != 0:
                return []
            symbols = j.get("result", {}).get("list", [])
            usdt = [s for s in symbols if s.get("quoteCurrency") == "USDT" and s.get("status") == "Trading" and s.get("settlementCurrency") == "USDT"]
            return usdt

    async def fetch_kline(self, symbol: str, timeframe: str = "15", limit: int = 500) -> list:
        url = f"https://api.bybit.com/v5/market/kline?symbol={symbol}&interval={timeframe}&limit={limit}"
        async with self.session.get(url) as resp:
            j = await resp.json()
            if j.get("retCode", 0) != 0:
                return []
            return j.get("result", {}).get("list", [])

    async def fetch_ticker(self, symbol: str) -> dict:
        url = f"https://api.bybit.com/v5/market/tickers?symbol={symbol}"
        async with self.session.get(url) as resp:
            j = await resp.json()
            return j.get("result", {})

class Scanner:
    def __init__(self):
        self.session = aiohttp.ClientSession()
        self.api = BybitHTTP(self.session)
        self.store = SignalStore(settings.SQLITE_DB)
        self._task: asyncio.Task | None = None
        self._stop = asyncio.Event()
        self.timeframes = {"HTF": ["240", "60"], "LTF": ["15", "5"]}

    async def start(self):
        await self.store.init()
        self._stop.clear()
        self._task = asyncio.create_task(self._loop())

    async def stop(self):
        self._stop.set()
        if self._task:
            await self._task
        await self.session.close()
        await self.store.close()

    async def _loop(self):
        while not self._stop.is_set():
            start = time.time()
            try:
                await self.run_scan_once()
            except Exception as e:
                logger.exception("Error in run_scan_once: %s", e)
            elapsed = time.time() - start
            wait = max(1, settings.SCAN_INTERVAL - elapsed)
            await asyncio.wait([self._stop.wait()], timeout=wait)

    async def run_scan_once(self):
        logger.info("Fetching instruments...")
        instruments = await self.api.fetch_instruments()
        symbols = [s["name"] for s in instruments if s.get("name")]
        logger.info("Found %d symbols", len(symbols))
        tasks = []
        sem = asyncio.Semaphore(6)
        for sym in symbols:
            tasks.append(self._process_symbol(sym, sem))
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _process_symbol(self, symbol: str, sem: asyncio.Semaphore):
        async with sem:
            try:
                klines = {}
                for tf in set(self.timeframes["HTF"] + self.timeframes["LTF"]):
                    raw = await self.api.fetch_kline(symbol, timeframe=tf, limit=500)
                    if not raw:
                        klines[tf] = None
                        continue
                    df = pd.DataFrame(raw, columns=["ts","open","high","low","close","volume"])
                    df["open"] = df["open"].astype(float)
                    df["high"] = df["high"].astype(float)
                    df["low"] = df["low"].astype(float)
                    df["close"] = df["close"].astype(float)
                    df["volume"] = df["volume"].astype(float)
                    df["ts"] = pd.to_datetime(df["ts"], unit="ms")
                    df = df.set_index("ts")
                    klines[tf] = df
                ltf_5 = klines.get("5")
                if ltf_5 is None or len(ltf_5) < 50:
                    return
                avg_vol = ltf_5["volume"].tail(20).mean()
                if avg_vol < 1:
                    return
                await self.analyze_and_send(symbol, klines)
            except Exception as e:
                logger.exception("Failed processing %s: %s", symbol, e)

    async def analyze_and_send(self, symbol: str, klines: dict):
        df_4h = klines.get("240")
        df_1h = klines.get("60")
        df_15 = klines.get("15")
        df_5 = klines.get("5")
        if df_4h is None or df_1h is None or df_15 is None or df_5 is None:
            return

        df_4h = add_indicators(df_4h)
        df_1h = add_indicators(df_1h)
        df_15 = add_indicators(df_15)
        df_5 = add_indicators(df_5)

        bullish_4h = is_trending_bull(df_4h)
        bearish_4h = is_trending_bear(df_4h)

        struct_4h = detect_bos_choch(df_4h)
        liq_4h = detect_liquidity_sweep(df_4h)
        fvg_4h = find_fvg(df_4h)
        obs_4h = find_order_blocks(df_4h)

        long_score = 0
        breakdown = {}
        reasons = []
        if bullish_4h:
            long_score += 20
            breakdown["htf_alignment"] = 20
            reasons.append("HTF Bullish")
        if struct_4h.get("bos") and struct_4h.get("direction") == "bull":
            long_score += 15
            breakdown["bos"] = 15
            reasons.append("BOS up")
        if liq_4h.get("sweep_down"):
            long_score += 15
            breakdown["liq_sweep"] = 15
            reasons.append("Liquidity Sweep Down")
        if any(z["type"] == "bull" for z in fvg_4h):
            long_score += 10
            breakdown["fvg"] = 10
            reasons.append("Bullish FVG")
        if any(o["type"] == "bull" for o in obs_4h):
            long_score += 15
            breakdown["ob"] = 15
            reasons.append("Bullish Order Block")
        if confirm_volume(df_15):
            long_score += 10
            breakdown["volume"] = 10
            reasons.append("Volume Confirmation")

        entry = float(df_5["close"].iloc[-1])
        sl_candidates = []
        for o in obs_4h:
            if o["type"] == "bull":
                sl_candidates.append(o["low"])
        for z in fvg_4h:
            if z["type"] == "bull":
                sl_candidates.append(z["low"])
        if sl_candidates:
            sl = min(sl_candidates)
        else:
            sl = entry - (df_5["atr"].iloc[-1] * 1.5 if "atr" in df_5.columns else (entry * 0.01))
        tp = float(df_4h["high"].iloc[-50:].max())
        rr = compute_rr(entry, sl, tp)
        if rr >= 3:
            long_score += 5
            breakdown["rr_gt_3"] = 5
            reasons.append("RR>3")

        long_score = min(100, long_score)
        confidence_long = int(long_score)

        short_score = 0
        short_breakdown = {}
        short_reasons = []
        if bearish_4h:
            short_score += 20; short_breakdown["htf_alignment"]=20; short_reasons.append("HTF Bearish")
        if struct_4h.get("bos") and struct_4h.get("direction") == "bear":
            short_score += 15; short_breakdown["bos"]=15; short_reasons.append("BOS down")
        if liq_4h.get("sweep_up"):
            short_score += 15; short_breakdown["liq_sweep"]=15; short_reasons.append("Liquidity Sweep Up")
        if any(z["type"] == "bear" for z in fvg_4h):
            short_score += 10; short_breakdown["fvg"]=10; short_reasons.append("Bearish FVG")
        if any(o["type"] == "bear" for o in obs_4h):
            short_score += 15; short_breakdown["ob"]=15; short_reasons.append("Bearish Order Block")
        if confirm_volume(df_15):
            short_score += 10; short_breakdown["volume"]=10; short_reasons.append("Volume Confirmation")

        entry_s = float(df_5["close"].iloc[-1])
        sl_candidates_s = []
        for o in obs_4h:
            if o["type"] == "bear":
                sl_candidates_s.append(o["high"])
        for z in fvg_4h:
            if z["type"] == "bear":
                sl_candidates_s.append(z["high"])
        if sl_candidates_s:
            sl_s = max(sl_candidates_s)
        else:
            sl_s = entry_s + (df_5["atr"].iloc[-1] * 1.5 if "atr" in df_5.columns else (entry_s * 0.01))
        tp_s = float(df_4h["low"].iloc[-50:].min())
        rr_s = compute_rr(entry_s, sl_s, tp_s)
        if rr_s >= 3:
            short_score += 5; short_breakdown["rr_gt_3"]=5; short_reasons.append("RR>3")
        short_score = min(100, short_score)
        confidence_short = int(short_score)

        if confidence_long >= settings.MIN_CONFIDENCE:
            zone = "HTF_OB_FVG"
            fingerprint = make_fingerprint(symbol, "LONG", entry, "4H", zone)
            exists = await self.store.exists(fingerprint)
            if not exists:
                payload = {
                    "symbol": symbol,
                    "direction": "LONG",
                    "entry": entry,
                    "stop_loss": sl,
                    "take_profit": [tp],
                    "confidence": confidence_long,
                    "score": long_score,
                    "reasons": reasons,
                    "breakdown": breakdown,
                }
                await self.store.save(fingerprint, symbol, "LONG", entry, sl, [tp], confidence_long, long_score, payload)
                text = self._format_message("LONG", symbol, "15M", entry, sl, [tp], rr, reasons, confidence_long)
                if settings.TELEGRAM_CHAT_ID:
                    await send_signal_text(settings.TELEGRAM_CHAT_ID, text)
                overlays = {"fvg": fvg_4h, "obs": obs_4h, "entry": entry, "sl": sl, "tps": [tp]}
                chart = generate_chart(df_15, symbol, overlays)
                if settings.TELEGRAM_CHAT_ID:
                    await send_chart(settings.TELEGRAM_CHAT_ID, chart, caption=f"Signal {symbol} LONG {confidence_long}%")
        if confidence_short >= settings.MIN_CONFIDENCE:
            zone = "HTF_OB_FVG"
            fingerprint = make_fingerprint(symbol, "SHORT", entry_s, "4H", zone)
            exists = await self.store.exists(fingerprint)
            if not exists:
                payload = {
                    "symbol": symbol,
                    "direction": "SHORT",
                    "entry": entry_s,
                    "stop_loss": sl_s,
                    "take_profit": [tp_s],
                    "confidence": confidence_short,
                    "score": short_score,
                    "reasons": short_reasons,
                    "breakdown": short_breakdown,
                }
                await self.store.save(fingerprint, symbol, "SHORT", entry_s, sl_s, [tp_s], confidence_short, short_score, payload)
                text = self._format_message("SHORT", symbol, "15M", entry_s, sl_s, [tp_s], rr_s, short_reasons, confidence_short)
                if settings.TELEGRAM_CHAT_ID:
                    await send_signal_text(settings.TELEGRAM_CHAT_ID, text)
                overlays = {"fvg": fvg_4h, "obs": obs_4h, "entry": entry_s, "sl": sl_s, "tps": [tp_s]}
                chart = generate_chart(df_15, symbol, overlays)
                if settings.TELEGRAM_CHAT_ID:
                    await send_chart(settings.TELEGRAM_CHAT_ID, chart, caption=f"Signal {symbol} SHORT {confidence_short}%")

    def _format_message(self, side: str, symbol: str, timeframe: str, entry: float, sl: float, tps: list, rr: float, reasons: list, confidence: int) -> str:
        lines = []
        lines.append(f"🚀 <b>{side} SIGNAL</b>")
        lines.append(f"Монета: <code>{symbol}</code>")
        lines.append(f"Таймфрейм: {timeframe}")
        lines.append(f"Entry: {entry}")
        lines.append(f"Stop Loss: {sl}")
        for i, tp in enumerate(tps, start=1):
            lines.append(f"Take Profit {i}: {tp}")
        lines.append(f"Risk Reward: {rr}")
        lines.append("")
        lines.append("Причины:")
        for r in reasons:
            lines.append(f"✅ {r}")
        lines.append("")
        lines.append(f"Уровень уверенности: {confidence}%")
        return "\n".join(lines)
