"""Analysis pipeline orchestration."""
from __future__ import annotations

import hashlib
import time
from typing import Any, Callable, Dict, Optional

from advisor import config
from advisor.services import formatter, hermes_agents, indicators, mock_tushare

ProgressCallback = Callable[[str, str, int], None]

_cache: Dict[str, tuple[float, Dict[str, Any]]] = {}


def _cache_key(query: str) -> str:
    return hashlib.sha256(query.strip().lower().encode("utf-8")).hexdigest()


def _get_cached(query: str) -> Optional[Dict[str, Any]]:
    if config.ANALYSIS_CACHE_TTL <= 0:
        return None
    key = _cache_key(query)
    entry = _cache.get(key)
    if not entry:
        return None
    ts, payload = entry
    if time.time() - ts > config.ANALYSIS_CACHE_TTL:
        _cache.pop(key, None)
        return None
    return payload


def _set_cached(query: str, payload: Dict[str, Any]) -> None:
    if config.ANALYSIS_CACHE_TTL <= 0:
        return
    _cache[_cache_key(query)] = (time.time(), payload)


def analyze_stock(
    query: str,
    on_progress: Optional[ProgressCallback] = None,
    *,
    use_cache: bool = True,
) -> Dict[str, Any]:
    cached = _get_cached(query) if use_cache else None
    if cached is not None:
        if on_progress:
            on_progress("done", "命中缓存，直接返回", 100)
        return cached

    if on_progress:
        on_progress("data_load", "加载行情与指标…", 8)

    bundle = mock_tushare.get_stock_bundle(query)
    if not bundle:
        raise ValueError(f"未找到股票: {query}")

    input_data = indicators.build_input_data(bundle)
    pipeline_result = hermes_agents.run_pipeline(input_data, on_progress=on_progress)

    if on_progress:
        on_progress("format", "生成报告…", 95)

    result = formatter.format_response(bundle, input_data, pipeline_result)
    _set_cached(query, result)
    return result


def search_stocks(query: str) -> list:
    return mock_tushare.search_stocks(query)
