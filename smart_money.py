"""
Основные детекторы Smart Money Concepts.
"""
from typing import Optional, Dict, List, Tuple
import pandas as pd
import numpy as np
from indicators import add_indicators, is_trending_bull, is_trending_bear
import logging

logger = logging.getLogger("smart_money")

def detect_swings(df: pd.DataFrame, left: int = 3, right: int = 3) -> Dict[str, List[int]]:
    highs = []
    lows = []
    for i in range(left, len(df) - right):
        window = df["high"].iloc[i - left : i + right + 1]
        if df["high"].iloc[i] == window.max():
            highs.append(i)
        window_low = df["low"].iloc[i - left : i + right + 1]
        if df["low"].iloc[i] == window_low.min():
            lows.append(i)
    return {"highs": highs, "lows": lows}

def detect_bos_choch(df: pd.DataFrame) -> Dict[str, bool]:
    swings = detect_swings(df, left=3, right=3)
    highs = swings["highs"]
    lows = swings["lows"]
    if not highs or not lows:
        return {"bos": False, "choch": False, "direction": None}
    last_high = df["high"].iloc[highs[-1]]
    prev_high = df["high"].iloc[highs[-2]] if len(highs) > 1 else None
    last_low = df["low"].iloc[lows[-1]]
    prev_low = df["low"].iloc[lows[-2]] if len(lows) > 1 else None

    bos = False
    choch = False
    direction = None

    if prev_high is not None and last_high > prev_high:
        bos = True
        direction = "bull"
    if prev_low is not None and last_low < prev_low:
        bos = True
        direction = "bear"

    if direction == "bull":
        if prev_low is not None and df["close"].iloc[-1] > prev_high:
            choch = True
    elif direction == "bear":
        if prev_high is not None and df["close"].iloc[-1] < prev_low:
            choch = True

    return {"bos": bos, "choch": choch, "direction": direction}

def find_fvg(df: pd.DataFrame, lookback: int = 50) -> List[Dict]:
    zones = []
    for i in range(2, min(len(df), lookback)):
        a_open = df["open"].iloc[-i]
        a_close = df["close"].iloc[-i]
        b_open = df["open"].iloc[-i+1] if (-i+1) >= -len(df) else None
        b_close = df["close"].iloc[-i+1] if (-i+1) >= -len(df) else None
        try:
            a_body_low = min(a_open, a_close)
            a_body_high = max(a_open, a_close)
            b_body_low = min(b_open, b_close)
            b_body_high = max(b_open, b_close)
            if a_body_high < b_body_low:
                zones.append({"type": "bull", "low": a_body_high, "high": b_body_low, "start_idx": len(df)-i, "end_idx": len(df)-i+1})
            if a_body_low > b_body_high:
                zones.append({"type": "bear", "low": b_body_high, "high": a_body_low, "start_idx": len(df)-i, "end_idx": len(df)-i+1})
        except Exception:
            continue
    return zones

def find_order_blocks(df: pd.DataFrame, lookback: int = 60) -> List[Dict]:
    obs = []
    vol_mean = df["volume"].rolling(20, min_periods=1).mean()
    for i in range(3, min(len(df), lookback)):
        body = abs(df["close"].iloc[-i] - df["open"].iloc[-i])
        body_prev = abs(df["close"].iloc[-i-1] - df["open"].iloc[-i-1])
        if body_prev == 0:
            continue
        if body > 1.5 * body_prev and df["volume"].iloc[-i] > vol_mean.iloc[-i]:
            if df["close"].iloc[-i] > df["open"].iloc[-i]:
                low = min(df["open"].iloc[-i], df["close"].iloc[-i])
                high = max(df["open"].iloc[-i], df["close"].iloc[-i])
                obs.append({"type": "bull", "low": low, "high": high, "idx": len(df)-i})
            else:
                low = min(df["open"].iloc[-i], df["close"].iloc[-i])
                high = max(df["open"].iloc[-i], df["close"].iloc[-i])
                obs.append({"type": "bear", "low": low, "high": high, "idx": len(df)-i})
    return obs

def detect_liquidity_sweep(df: pd.DataFrame, lookback: int = 50) -> Dict:
    if len(df) < 2:
        return {"sweep_up": False, "sweep_down": False}
    last_high = df["high"].iloc[-1]
    prev_highs = df["high"].iloc[:-1].tail(lookback)
    recent_high = prev_highs.max() if not prev_highs.empty else df["high"].iloc[:-1].max()
    last_low = df["low"].iloc[-1]
    prev_lows = df["low"].iloc[:-1].tail(lookback)
    recent_low = prev_lows.min() if not prev_lows.empty else df["low"].iloc[:-1].min()
    sweep_up = last_high > recent_high
    sweep_down = last_low < recent_low
    return {"sweep_up": bool(sweep_up), "sweep_down": bool(sweep_down)}

def confirm_volume(df: pd.DataFrame, multiplier: float = 1.5) -> bool:
    mean_vol = df["volume"].rolling(20, min_periods=1).mean().iloc[-1]
    return df["volume"].iloc[-1] > multiplier * mean_vol

def confirm_open_interest(oi_series: pd.Series) -> bool:
    if oi_series is None or len(oi_series) < 3:
        return False
    return oi_series.iloc[-1] > oi_series.iloc[-3]

def compute_rr(entry: float, stop_loss: float, take_profit: float) -> float:
    if stop_loss == entry:
        return 0.0
    risk = abs(entry - stop_loss)
    reward = abs(take_profit - entry)
    if risk == 0:
        return 0.0
    return round(reward / risk, 2)
