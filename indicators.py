"""
Обёртки для технических индикаторов (ta, numpy, pandas).
"""
import pandas as pd
import numpy as np
from ta.volatility import AverageTrueRange
from ta.momentum import RSIIndicator

def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if len(df) < 3:
        return df
    try:
        df["atr"] = AverageTrueRange(high=df["high"], low=df["low"], close=df["close"], window=14).average_true_range()
    except Exception:
        df["atr"] = df["high"] - df["low"]
    try:
        df["rsi"] = RSIIndicator(close=df["close"], window=14).rsi()
    except Exception:
        df["rsi"] = 50.0
    df["vol_mean_20"] = df["volume"].rolling(window=20, min_periods=1).mean()
    df["ma50"] = df["close"].rolling(50).mean()
    df["ma200"] = df["close"].rolling(200).mean()
    return df

def is_trending_bull(df: pd.DataFrame) -> bool:
    if "ma50" not in df.columns or "ma200" not in df.columns:
        df = add_indicators(df)
    if df["ma50"].isna().iloc[-1] or df["ma200"].isna().iloc[-1]:
        return False
    return df["ma50"].iloc[-1] > df["ma200"].iloc[-1] and df["close"].iloc[-1] > df["ma50"].iloc[-1]

def is_trending_bear(df: pd.DataFrame) -> bool:
    if "ma50" not in df.columns or "ma200" not in df.columns:
        df = add_indicators(df)
    if df["ma50"].isna().iloc[-1] or df["ma200"].isna().iloc[-1]:
        return False
    return df["ma50"].iloc[-1] < df["ma200"].iloc[-1] and df["close"].iloc[-1] < df["ma50"].iloc[-1]
