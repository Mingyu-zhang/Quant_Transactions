"""
技术分析指标计算模块
基于 pandas-ta / ta-lib（如已安装）
"""
from typing import List, Optional
from ..models import HistoricalBar


def to_series(bars: List[HistoricalBar], field: str = "close") -> List[float]:
    return [getattr(b, field) for b in bars]


def sma(values: List[float], period: int) -> List[Optional[float]]:
    """简单移动平均"""
    result = [None] * len(values)
    for i in range(period - 1, len(values)):
        result[i] = sum(values[i - period + 1: i + 1]) / period
    return result


def ema(values: List[float], period: int) -> List[Optional[float]]:
    """指数移动平均"""
    result: List[Optional[float]] = [None] * len(values)
    k = 2 / (period + 1)
    for i, v in enumerate(values):
        if i < period - 1:
            continue
        if i == period - 1:
            result[i] = sum(values[:period]) / period
        else:
            result[i] = v * k + result[i - 1] * (1 - k)  # type: ignore
    return result


def rsi(values: List[float], period: int = 14) -> List[Optional[float]]:
    """RSI 相对强弱指数"""
    result: List[Optional[float]] = [None] * len(values)
    gains, losses = [], []
    for i in range(1, len(values)):
        diff = values[i] - values[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    for i in range(period - 1, len(gains)):
        avg_gain = sum(gains[i - period + 1: i + 1]) / period
        avg_loss = sum(losses[i - period + 1: i + 1]) / period
        if avg_loss == 0:
            result[i + 1] = 100.0
        else:
            rs = avg_gain / avg_loss
            result[i + 1] = 100 - 100 / (1 + rs)
    return result


def macd(
    values: List[float],
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> dict:
    """MACD 指标"""
    ema_fast = ema(values, fast)
    ema_slow = ema(values, slow)
    dif = [
        (f - s) if f is not None and s is not None else None
        for f, s in zip(ema_fast, ema_slow)
    ]
    dea_vals = [v for v in dif if v is not None]
    dea_raw = ema(dea_vals, signal) if dea_vals else []
    # 对齐长度
    dea: List[Optional[float]] = [None] * len(values)
    offset = len(dif) - len([v for v in dif if v is None and True] + dea_raw)
    for i, v in enumerate(dea_raw):
        dea[i + len(dif) - len(dea_raw)] = v

    hist_macd = [
        (2 * (d - e)) if d is not None and e is not None else None
        for d, e in zip(dif, dea)
    ]
    return {"dif": dif, "dea": dea, "hist": hist_macd}


def bollinger_bands(
    values: List[float], period: int = 20, std_dev: float = 2.0
) -> dict:
    """布林带"""
    import math
    mid = sma(values, period)
    upper, lower = [], []
    for i, m in enumerate(mid):
        if m is None:
            upper.append(None)
            lower.append(None)
            continue
        window = values[i - period + 1: i + 1]
        variance = sum((x - m) ** 2 for x in window) / period
        std = math.sqrt(variance)
        upper.append(m + std_dev * std)
        lower.append(m - std_dev * std)
    return {"upper": upper, "mid": mid, "lower": lower}


def compute_summary(bars: List[HistoricalBar]) -> dict:
    """计算一组 K 线的综合技术摘要"""
    if not bars:
        return {}
    closes = to_series(bars, "close")
    latest = closes[-1]
    rsi_vals = rsi(closes)
    sma20 = sma(closes, min(20, len(closes)))
    sma60 = sma(closes, min(60, len(closes)))
    macd_result = macd(closes)

    last_rsi = next((v for v in reversed(rsi_vals) if v is not None), None)
    last_sma20 = next((v for v in reversed(sma20) if v is not None), None)
    last_sma60 = next((v for v in reversed(sma60) if v is not None), None)
    last_macd_dif = next((v for v in reversed(macd_result["dif"]) if v is not None), None)
    last_macd_dea = next((v for v in reversed(macd_result["dea"]) if v is not None), None)

    signals = []
    if last_rsi is not None:
        if last_rsi > 70:
            signals.append("RSI超买(>70)")
        elif last_rsi < 30:
            signals.append("RSI超卖(<30)")
    if last_sma20 and latest > last_sma20:
        signals.append("价格在MA20上方")
    elif last_sma20:
        signals.append("价格在MA20下方")
    if last_macd_dif and last_macd_dea:
        if last_macd_dif > last_macd_dea:
            signals.append("MACD金叉")
        else:
            signals.append("MACD死叉")

    return {
        "latest_close": latest,
        "rsi": round(last_rsi, 2) if last_rsi else None,
        "sma20": round(last_sma20, 2) if last_sma20 else None,
        "sma60": round(last_sma60, 2) if last_sma60 else None,
        "macd_dif": round(last_macd_dif, 4) if last_macd_dif else None,
        "macd_dea": round(last_macd_dea, 4) if last_macd_dea else None,
        "signals": signals,
    }
