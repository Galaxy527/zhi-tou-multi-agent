"""Mock Tushare data layer with deterministic seed + hash-based generation."""
from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

TABLES = [
    ("daily", "A股日线数据"),
    ("daily_basic", "每日基础指标"),
    ("stock_basic", "股票列表"),
    ("trade_cal", "交易日历"),
    ("income", "利润表"),
    ("balancesheet", "资产负债表"),
    ("cashflow", "现金流量表"),
]

_DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "stocks"
_PROFILES_PATH = Path(__file__).resolve().parent.parent / "data" / "stock_profiles.json"


def _load_curated_stocks() -> Dict[str, Dict[str, Any]]:
    curated: Dict[str, Dict[str, Any]] = {}
    if not _DATA_DIR.is_dir():
        return curated
    for path in sorted(_DATA_DIR.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            symbol = str(payload.get("stock", {}).get("symbol") or path.stem)
            curated[symbol] = payload
        except (json.JSONDecodeError, OSError):
            continue
    return curated


CURATED_STOCKS: Dict[str, Dict[str, Any]] = _load_curated_stocks()

SEED_STOCKS: List[Dict[str, Any]] = [
    {
        "ts_code": "600519.SH",
        "symbol": "600519",
        "name": "贵州茅台",
        "industry": "白酒",
        "market_cap": 2.12e12,
        "price": 1688.0,
        "pct_chg": 2.35,
    },
    {
        "ts_code": "000858.SZ",
        "symbol": "000858",
        "name": "五粮液",
        "industry": "白酒",
        "market_cap": 5.8e11,
        "price": 148.5,
        "pct_chg": 1.12,
    },
    {
        "ts_code": "601318.SH",
        "symbol": "601318",
        "name": "中国平安",
        "industry": "保险",
        "market_cap": 8.5e11,
        "price": 46.8,
        "pct_chg": -0.42,
    },
    {
        "ts_code": "300750.SZ",
        "symbol": "300750",
        "name": "宁德时代",
        "industry": "电池",
        "market_cap": 9.2e11,
        "price": 198.6,
        "pct_chg": 3.15,
    },
    {
        "ts_code": "000001.SZ",
        "symbol": "000001",
        "name": "平安银行",
        "industry": "银行",
        "market_cap": 2.1e11,
        "price": 10.85,
        "pct_chg": 0.28,
    },
    {
        "ts_code": "002594.SZ",
        "symbol": "002594",
        "name": "比亚迪",
        "industry": "汽车",
        "market_cap": 7.45e11,
        "price": 256.8,
        "pct_chg": 1.86,
    },
    {
        "ts_code": "000333.SZ",
        "symbol": "000333",
        "name": "美的集团",
        "industry": "家电",
        "market_cap": 5.2e11,
        "price": 68.5,
        "pct_chg": 2.42,
    },
    {
        "ts_code": "601012.SH",
        "symbol": "601012",
        "name": "隆基绿能",
        "industry": "光伏",
        "market_cap": 1.28e11,
        "price": 16.9,
        "pct_chg": -3.15,
    },
]

_curated_profiles: Dict[str, Dict[str, Any]] = {}


def _load_curated_profiles() -> Dict[str, Dict[str, Any]]:
    global _curated_profiles
    if _curated_profiles:
        return _curated_profiles
    if _PROFILES_PATH.is_file():
        try:
            raw = json.loads(_PROFILES_PATH.read_text(encoding="utf-8"))
            _curated_profiles = {k: v for k, v in raw.items() if isinstance(v, dict)}
        except (json.JSONDecodeError, OSError):
            _curated_profiles = {}
    return _curated_profiles


def _merge_curated_seed_stocks() -> None:
    """Overlay stock_profiles.json entries onto SEED_STOCKS (by symbol)."""
    profiles = _load_curated_profiles()
    if not profiles:
        return
    by_symbol = {s["symbol"]: i for i, s in enumerate(SEED_STOCKS)}
    for symbol, profile in profiles.items():
        stock = profile.get("stock")
        if not stock:
            continue
        row = dict(stock)
        if symbol in by_symbol:
            SEED_STOCKS[by_symbol[symbol]].update(row)
        else:
            SEED_STOCKS.append(row)


_merge_curated_seed_stocks()

# Curated bundles (e.g. advisor/data/stocks/002594.json) extend the searchable universe.
for _sym, _payload in CURATED_STOCKS.items():
    stock = _payload.get("stock")
    if not stock:
        continue
    if not any(s["symbol"] == stock["symbol"] for s in SEED_STOCKS):
        SEED_STOCKS.append(dict(stock))

_sync_state: Dict[str, Any] = {
    "connected": True,
    "version": "pro_v1.3.2",
    "last_sync": datetime.now(),
    "tables": {name: {"progress": 100, "ready": True} for name, _ in TABLES},
}


def _rng(symbol: str) -> random.Random:
    h = hashlib.md5(symbol.encode()).hexdigest()
    return random.Random(int(h[:8], 16))


def _resolve_symbol(query: str) -> Optional[Dict[str, Any]]:
    q = (query or "").strip().upper()
    if not q:
        return None
    for s in SEED_STOCKS:
        if q in (s["ts_code"], s["symbol"], s["name"], s["name"].upper()):
            return dict(s)
    for payload in CURATED_STOCKS.values():
        stock = payload.get("stock", {})
        if q in (stock.get("ts_code", ""), stock.get("symbol", ""), stock.get("name", ""), str(stock.get("name", "")).upper()):
            return dict(stock)
    # Hash-based synthetic stock
    digits = "".join(c for c in q if c.isdigit())
    if len(digits) >= 6:
        code = digits[:6]
        suffix = ".SH" if code.startswith(("6", "9")) else ".SZ"
        rng = _rng(code)
        names = ["华信科技", "东方智造", "蓝海能源", "星辰材料", "远景医疗"]
        industries = ["科技", "制造", "能源", "材料", "医疗"]
        idx = rng.randint(0, len(names) - 1)
        price = round(rng.uniform(8, 120), 2)
        return {
            "ts_code": f"{code}{suffix}",
            "symbol": code,
            "name": names[idx],
            "industry": industries[idx],
            "market_cap": round(rng.uniform(5e9, 5e11), 0),
            "price": price,
            "pct_chg": round(rng.uniform(-5, 5), 2),
        }
    return None


def search_stocks(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    q = (query or "").strip().lower()
    if not q:
        return [dict(s) for s in SEED_STOCKS[:limit]]
    results = []
    for s in SEED_STOCKS:
        if q in s["symbol"] or q in s["name"].lower() or q in s["ts_code"].lower():
            results.append(dict(s))
    resolved = _resolve_symbol(query)
    if resolved and not any(r["ts_code"] == resolved["ts_code"] for r in results):
        results.append(resolved)
    return results[:limit]


def get_stock(query: str) -> Optional[Dict[str, Any]]:
    return _resolve_symbol(query)


def _curated_financials(symbol: str) -> Optional[Dict[str, Any]]:
    payload = CURATED_STOCKS.get(symbol)
    if payload and payload.get("financials"):
        return dict(payload["financials"])
    profiles = _load_curated_profiles()
    profile = profiles.get(symbol, {})
    if profile.get("financials"):
        return dict(profile["financials"])
    return None


def _curated_profile(symbol: str) -> Dict[str, Any]:
    payload = CURATED_STOCKS.get(symbol, {})
    profiles = _load_curated_profiles()
    merged = dict(profiles.get(symbol, {}))
    if payload:
        merged.update({k: v for k, v in payload.items() if k != "stock"})
    return merged


def _gen_daily(symbol: str, days: int = 120, *, bias: Optional[str] = None) -> List[Dict[str, Any]]:
    rng = _rng(symbol)
    base = get_stock(symbol) or {"price": 50.0}
    price = float(base["price"]) / (1 + float(base.get("pct_chg", 0)) / 100)
    rows = []
    dt = datetime.now()
    for i in range(days):
        d = (dt - timedelta(days=days - i)).strftime("%Y%m%d")
        if bias == "strong_uptrend":
            change = rng.uniform(-0.006, 0.048)
            vol = int(rng.uniform(2e7, 8e7))
        elif bias == "strong_downtrend":
            change = rng.uniform(-0.048, 0.006)
            vol = int(rng.uniform(2e7, 9e7))
        elif bias == "uptrend":
            change = rng.uniform(-0.012, 0.038)
            vol = int(rng.uniform(5e5, 5e7))
        elif bias == "downtrend":
            change = rng.uniform(-0.038, 0.012)
            vol = int(rng.uniform(5e5, 5e7))
        else:
            change = rng.uniform(-0.03, 0.03)
            vol = int(rng.uniform(5e5, 5e7))
        open_p = price
        close = round(price * (1 + change), 2)
        high = round(max(open_p, close) * (1 + rng.uniform(0, 0.015)), 2)
        low = round(min(open_p, close) * (1 - rng.uniform(0, 0.015)), 2)
        rows.append(
            {
                "trade_date": d,
                "open": open_p,
                "high": high,
                "low": low,
                "close": close,
                "vol": vol,
                "amount": round(close * vol, 2),
            }
        )
        price = close
    return rows


def _gen_financials(symbol: str) -> Dict[str, Any]:
    curated = _curated_financials(symbol)
    if curated:
        return curated

    rng = _rng(symbol + "_fin")
    revenue = rng.uniform(1e9, 1e11)
    net_profit = revenue * rng.uniform(0.05, 0.25)
    total_assets = revenue * rng.uniform(1.5, 4.0)
    total_liab = total_assets * rng.uniform(0.2, 0.6)
    equity = total_assets - total_liab
    roe = net_profit / equity * 100 if equity else 0
    pe = rng.uniform(8, 45)
    pb = rng.uniform(0.8, 8)
    debt_ratio = total_liab / total_assets * 100 if total_assets else 0
    ocf = net_profit * rng.uniform(0.8, 1.3)
    return {
        "revenue": round(revenue, 2),
        "net_profit": round(net_profit, 2),
        "total_assets": round(total_assets, 2),
        "total_liab": round(total_liab, 2),
        "equity": round(equity, 2),
        "roe": round(roe, 2),
        "pe": round(pe, 2),
        "pb": round(pb, 2),
        "debt_ratio": round(debt_ratio, 2),
        "operating_cashflow": round(ocf, 2),
        "revenue_growth": round(rng.uniform(-5, 25), 2),
        "profit_growth": round(rng.uniform(-10, 30), 2),
    }


def get_stock_bundle(query: str) -> Optional[Dict[str, Any]]:
    stock = get_stock(query)
    if not stock:
        return None
    symbol = stock["symbol"]
    profile = _curated_profile(symbol)
    daily_bias = profile.get("daily_bias")
    daily = profile.get("daily") or _gen_daily(symbol, bias=daily_bias)
    fin = _gen_financials(symbol)
    latest = daily[-1]
    stock = dict(stock)
    stock["price"] = latest["close"]
    prev = daily[-2]["close"] if len(daily) > 1 else latest["close"]
    stock["pct_chg"] = round((latest["close"] - prev) / prev * 100, 2) if prev else 0
    stock["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    daily_basic = profile.get("daily_basic") or {
        "pe": fin["pe"],
        "pb": fin["pb"],
        "turnover_rate": _rng(symbol).uniform(0.5, 5),
    }
    bundle = {
        "stock": stock,
        "daily": daily,
        "daily_basic": daily_basic,
        "income": fin,
        "balancesheet": {
            "total_assets": fin["total_assets"],
            "total_liab": fin["total_liab"],
            "debt_ratio": fin["debt_ratio"],
        },
        "cashflow": {"operating_cashflow": fin["operating_cashflow"]},
        "trade_cal": {"is_trading_day": True},
    }
    if profile.get("notes"):
        bundle["profile_notes"] = profile["notes"]
    if profile.get("demo_label"):
        bundle["demo_label"] = profile["demo_label"]
    return bundle


def get_data_status() -> Dict[str, Any]:
    last = _sync_state["last_sync"]
    delta = datetime.now() - last
    mins = max(1, int(delta.total_seconds() / 60))
    ready = sum(1 for t in _sync_state["tables"].values() if t["ready"])
    return {
        "connected": _sync_state["connected"],
        "version": _sync_state["version"],
        "last_sync": last.isoformat(),
        "last_sync_human": f"{mins}分钟前",
        "tables_ready": f"{ready}/{len(TABLES)} 就绪",
        "tables": [
            {
                "name": name,
                "label": label,
                "progress": _sync_state["tables"][name]["progress"],
                "ready": _sync_state["tables"][name]["ready"],
            }
            for name, label in TABLES
        ],
    }


def sync_all() -> Dict[str, Any]:
    _sync_state["last_sync"] = datetime.now()
    for name in _sync_state["tables"]:
        _sync_state["tables"][name] = {"progress": 100, "ready": True}
    return get_data_status()
