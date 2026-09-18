"""Technical and fundamental indicators from mock market data."""
from __future__ import annotations

import math
from typing import Any, Dict, List


def _sma(values: List[float], period: int) -> float:
    if len(values) < period:
        return values[-1] if values else 0.0
    return sum(values[-period:]) / period


def _ema(values: List[float], period: int) -> List[float]:
    if not values:
        return []
    k = 2 / (period + 1)
    out = [values[0]]
    for v in values[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def _rsi(closes: List[float], period: int = 14) -> float:
    if len(closes) < period + 1:
        return 50.0
    gains, losses = [], []
    for i in range(-period, 0):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - 100 / (1 + rs), 2)


def _macd(closes: List[float]) -> Dict[str, float]:
    if len(closes) < 26:
        return {"macd": 0, "signal": 0, "hist": 0}
    ema12 = _ema(closes, 12)
    ema26 = _ema(closes, 26)
    macd_line = [a - b for a, b in zip(ema12, ema26)]
    signal = _ema(macd_line, 9)
    hist = macd_line[-1] - signal[-1]
    return {
        "macd": round(macd_line[-1], 4),
        "signal": round(signal[-1], 4),
        "hist": round(hist, 4),
    }


def _volatility(closes: List[float], period: int = 20) -> float:
    if len(closes) < period + 1:
        return 0.0
    rets = []
    for i in range(-period, 0):
        if closes[i - 1]:
            rets.append((closes[i] - closes[i - 1]) / closes[i - 1])
    if not rets:
        return 0.0
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / len(rets)
    return round(math.sqrt(var) * math.sqrt(252) * 100, 2)


def build_input_data(bundle: Dict[str, Any]) -> Dict[str, Any]:
    stock = bundle["stock"]
    daily = bundle["daily"]
    fin = bundle["income"]
    closes = [float(d["close"]) for d in daily]
    vols = [float(d["vol"]) for d in daily]

    ma5 = round(_sma(closes, 5), 2)
    ma10 = round(_sma(closes, 10), 2)
    ma20 = round(_sma(closes, 20), 2)
    ma60 = round(_sma(closes, 60), 2)
    rsi14 = _rsi(closes)
    macd = _macd(closes)
    vol_ratio = round(vols[-1] / (_sma(vols, 5) or 1), 2)
    volatility = _volatility(closes)

    price = closes[-1]
    trend = "上涨" if price > ma20 > ma60 else "下跌" if price < ma20 < ma60 else "震荡"

    summary_parts = [
        f"{stock['name']}({stock['ts_code']}) 现价{price}，涨跌幅{stock['pct_chg']}%",
        f"均线 MA5={ma5} MA20={ma20} MA60={ma60}，趋势{trend}",
        f"RSI14={rsi14}，MACD柱={macd['hist']}，量比={vol_ratio}，年化波动率={volatility}%",
        f"PE={fin['pe']} PB={fin['pb']} ROE={fin['roe']}% 负债率={fin['debt_ratio']}%",
        f"营收增速{fin['revenue_growth']}% 净利增速{fin['profit_growth']}%",
    ]

    return {
        "stock": stock,
        "price": price,
        "pct_chg": stock["pct_chg"],
        "technical": {
            "ma5": ma5,
            "ma10": ma10,
            "ma20": ma20,
            "ma60": ma60,
            "rsi14": rsi14,
            "macd": macd,
            "volume_ratio": vol_ratio,
            "volatility": volatility,
            "trend_hint": trend,
        },
        "fundamental": {
            "pe": fin["pe"],
            "pb": fin["pb"],
            "roe": fin["roe"],
            "debt_ratio": fin["debt_ratio"],
            "revenue_growth": fin["revenue_growth"],
            "profit_growth": fin["profit_growth"],
            "operating_cashflow": fin["operating_cashflow"],
        },
        "summary_text": "\n".join(summary_parts),
    }
