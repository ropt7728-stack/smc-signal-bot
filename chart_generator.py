"""
Генерация графиков с обозначениями (mplfinance).
"""
import mplfinance as mpf
import pandas as pd
import os
from datetime import datetime
import matplotlib.pyplot as plt
import logging

logger = logging.getLogger("chart_generator")

def generate_chart(df: pd.DataFrame, asset: str, overlays: dict, out_dir: str = "charts") -> str:
    os.makedirs(out_dir, exist_ok=True)
    date_str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"{asset}_{date_str}.png"
    path = os.path.join(out_dir, filename)

    apds = []
    for zone in overlays.get("fvg", []):
        apds.append(mpf.make_addplot([zone["high"]] * len(df), type="line", color="orange", alpha=0.4))
        apds.append(mpf.make_addplot([zone["low"]] * len(df), type="line", color="orange", alpha=0.4))
    for ob in overlays.get("obs", []):
        apds.append(mpf.make_addplot([ob["high"]] * len(df), type="line", color="purple", alpha=0.6))
        apds.append(mpf.make_addplot([ob["low"]] * len(df), type="line", color="purple", alpha=0.6))
    if overlays.get("entry") is not None:
        apds.append(mpf.make_addplot([overlays["entry"]] * len(df), type="line", color="green"))
    if overlays.get("sl") is not None:
        apds.append(mpf.make_addplot([overlays["sl"]] * len(df), type="line", color="red"))
    for tp in overlays.get("tps", []):
        apds.append(mpf.make_addplot([tp] * len(df), type="line", color="blue", linestyle="--"))

    mc = mpf.make_marketcolors(up='g', down='r', inherit=True)
    s = mpf.make_mpf_style(marketcolors=mc)
    try:
        mpf.plot(df.tail(200), type="candle", style=s, addplot=apds, volume=True, savefig=dict(fname=path, dpi=150))
        logger.info("Saved chart to %s", path)
    except Exception as e:
        logger.exception("Chart generation failed: %s", e)
        fig, ax = plt.subplots(figsize=(12,6))
        ax.plot(df['close'].tail(200))
        fig.savefig(path)
    return path
