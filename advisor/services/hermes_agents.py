"""Hermes AIAgent wrapper for 5-agent investment research pipeline."""
from __future__ import annotations

import json
import logging
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

from advisor import config

logger = logging.getLogger(__name__)

AGENT_SPECS = {
    "data": {
        "prompt_file": "data_agent.txt",
        "schema": {
            "TREND": {"上涨", "下跌", "震荡"},
            "MOMENTUM": {"强", "中", "弱"},
            "VOLUME_SIGNAL": {"放量", "缩量", "正常"},
            "VOLATILITY": {"高", "中", "低"},
            "RISK_LEVEL": {"高", "中", "低"},
        },
        "fallback": "_fallback_data",
    },
    "tech": {
        "prompt_file": "tech_agent.txt",
        "schema": {
            "SIGNAL": {"看涨", "看跌", "中性"},
            "MA_TREND": {"多头", "空头", "纠缠"},
            "MOMENTUM": {"强", "中", "弱"},
            "KEY_LEVEL": {"突破", "回踩", "盘整"},
        },
        "fallback": "_fallback_tech",
    },
    "fund": {
        "prompt_file": "fund_agent.txt",
        "schema": {
            "VALUATION": {"低估", "合理", "高估"},
            "PROFIT_QUALITY": {"优", "良", "一般", "差"},
            "GROWTH": {"高", "中", "低"},
            "CASHFLOW": {"健康", "一般", "承压"},
        },
        "fallback": "_fallback_fund",
    },
    "risk": {
        "prompt_file": "risk_agent.txt",
        "schema": {
            "RISK_LEVEL": {"低", "中", "高"},
            "VALUATION_RISK": {"低", "中", "高"},
            "VOLATILITY_RISK": {"低", "中", "高"},
            "POSITION_ADVICE": {"可加仓", "持有观望", "减仓"},
        },
        "fallback": "_fallback_risk",
    },
    "pm": {
        "prompt_file": "pm_agent.txt",
        "schema": {},
        "fallback": "_fallback_pm",
    },
}


def _ensure_hermes_path() -> None:
    root = str(config.HERMES_REPO_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)


def check_hermes_ready() -> Dict[str, Any]:
    _ensure_hermes_path()
    import os

    os.environ.setdefault("HERMES_HOME", str(config.HERMES_HOME))
    try:
        from hermes_cli.runtime_provider import resolve_runtime_provider

        runtime = resolve_runtime_provider(
            requested=config.DEFAULT_PROVIDER,
            target_model=config.DEFAULT_MODEL,
        )
        has_key = bool((runtime.get("api_key") or "").strip())
        return {
            "hermes_home": str(config.HERMES_HOME),
            "provider": runtime.get("provider"),
            "model": config.DEFAULT_MODEL,
            "ready": has_key,
            "error": None if has_key else "API key not configured",
        }
    except Exception as exc:
        return {
            "hermes_home": str(config.HERMES_HOME),
            "provider": config.DEFAULT_PROVIDER,
            "model": config.DEFAULT_MODEL,
            "ready": False,
            "error": str(exc),
        }


def _load_prompt(name: str) -> str:
    path = config.PROMPTS_DIR / AGENT_SPECS[name]["prompt_file"]
    return path.read_text(encoding="utf-8")


def _extract_json(text: str) -> Dict[str, Any]:
    text = (text or "").strip()
    if not text:
        raise ValueError("empty response")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            raise
        return json.loads(match.group())


def _validate(data: Dict[str, Any], schema: Dict[str, set]) -> bool:
    for key, allowed in schema.items():
        if key not in data or data[key] not in allowed:
            return False
    return True


def _create_agent():
    _ensure_hermes_path()
    import os

    os.environ.setdefault("HERMES_HOME", str(config.HERMES_HOME))
    from run_agent import AIAgent
    from hermes_cli.runtime_provider import resolve_runtime_provider

    runtime = resolve_runtime_provider(
        requested=config.DEFAULT_PROVIDER,
        target_model=config.DEFAULT_MODEL,
    )
    agent = AIAgent(
        api_key=runtime.get("api_key"),
        base_url=runtime.get("base_url"),
        provider=runtime.get("provider"),
        requested_provider=runtime.get("requested_provider"),
        api_mode=runtime.get("api_mode"),
        model=config.DEFAULT_MODEL,
        quiet_mode=True,
        skip_memory=True,
        skip_context_files=True,
        enabled_toolsets=[],
        platform="cli",
    )
    agent.suppress_status_output = True
    agent.stream_delta_callback = None
    agent.tool_gen_callback = None
    return agent


def _run_llm(agent, system: str, user: str) -> str:
    result = agent.run_conversation(user_message=user, system_message=system)
    return (result.get("final_response") or "").strip()


def _run_agent(
    agent,
    name: str,
    input_data: Dict[str, Any],
    extra: Optional[Dict[str, Any]] = None,
    *,
    own_agent: bool = False,
) -> Tuple[Dict[str, Any], bool]:
    """Returns (parsed_json, used_fallback)."""
    spec = AGENT_SPECS[name]
    system = _load_prompt(name)
    payload = {"INPUT_DATA": input_data}
    if extra:
        payload.update(extra)
    user = json.dumps(payload, ensure_ascii=False, indent=2)

    local_agent = _create_agent() if own_agent or agent is None else agent
    for attempt in range(2 if config.AGENT_RETRY_ONCE else 1):
        try:
            raw = _run_llm(local_agent, system, user)
            parsed = _extract_json(raw)
            if spec["schema"] and not _validate(parsed, spec["schema"]):
                raise ValueError(f"schema validation failed for {name}")
            if name == "pm":
                if "user_display" not in parsed or "internal" not in parsed:
                    raise ValueError("pm missing user_display/internal")
            return parsed, False
        except Exception as exc:
            logger.warning("Agent %s attempt %s failed: %s", name, attempt + 1, exc)

    if own_agent or local_agent is not agent:
        try:
            local_agent.close()
        except Exception:
            pass

    fn_name = spec["fallback"]
    fallback_fn = globals()[fn_name]
    return fallback_fn(input_data, extra or {}), True


def _fallback_data(input_data: Dict[str, Any], _: Dict[str, Any]) -> Dict[str, Any]:
    tech = input_data.get("technical", {})
    trend = tech.get("trend_hint", "震荡")
    vol = tech.get("volatility", 20)
    vol_level = "高" if vol > 35 else "低" if vol < 15 else "中"
    vr = tech.get("volume_ratio", 1)
    vol_sig = "放量" if vr > 1.3 else "缩量" if vr < 0.7 else "正常"
    return {
        "TREND": trend,
        "MOMENTUM": "强" if tech.get("rsi14", 50) > 60 else "弱" if tech.get("rsi14", 50) < 40 else "中",
        "VOLUME_SIGNAL": vol_sig,
        "VOLATILITY": vol_level,
        "RISK_LEVEL": vol_level,
        "_fallback": True,
    }


def _fallback_tech(input_data: Dict[str, Any], _: Dict[str, Any]) -> Dict[str, Any]:
    tech = input_data.get("technical", {})
    price = input_data.get("price", 0)
    ma20 = tech.get("ma20", price)
    signal = "看涨" if price > ma20 else "看跌" if price < ma20 * 0.98 else "中性"
    return {
        "SIGNAL": signal,
        "MA_TREND": "多头" if tech.get("ma5", 0) > tech.get("ma20", 0) else "空头",
        "MOMENTUM": "中",
        "KEY_LEVEL": "盘整",
        "SUMMARY": f"均线{'上方' if price > ma20 else '下方'}运行（规则兜底）",
        "_fallback": True,
    }


def _fallback_fund(input_data: Dict[str, Any], _: Dict[str, Any]) -> Dict[str, Any]:
    f = input_data.get("fundamental", {})
    pe = f.get("pe", 20)
    profit_g = f.get("profit_growth", 0)
    ocf = f.get("operating_cashflow", 0)
    val = "低估" if pe < 15 else "高估" if pe > 35 else "合理"
    if profit_g < 0 or ocf < 0:
        quality = "差"
        growth = "低"
        cashflow = "承压"
    else:
        quality = "良" if f.get("roe", 0) > 12 else "一般"
        growth = "高" if profit_g > 15 else "中"
        cashflow = "健康" if ocf > 0 else "承压"
    return {
        "VALUATION": val,
        "PROFIT_QUALITY": quality,
        "GROWTH": growth,
        "CASHFLOW": cashflow,
        "SUMMARY": f"PE{pe}，估值{val}，净利增速{profit_g}%（规则兜底）",
        "_fallback": True,
    }


def _fallback_risk(input_data: Dict[str, Any], _: Dict[str, Any]) -> Dict[str, Any]:
    f = input_data.get("fundamental", {})
    tech = input_data.get("technical", {})
    vol = tech.get("volatility", 20)
    pe = f.get("pe", 20)
    v_risk = "高" if pe > 40 or vol > 40 else "低" if pe < 20 and vol < 25 else "中"
    return {
        "RISK_LEVEL": v_risk,
        "VALUATION_RISK": "高" if pe > 35 else "低" if pe < 18 else "中",
        "VOLATILITY_RISK": "高" if vol > 35 else "低",
        "POSITION_ADVICE": "持有观望" if v_risk == "高" else "可加仓",
        "SUMMARY": f"波动率{vol}%，估值风险{v_risk}（规则兜底）",
        "_fallback": True,
    }


def _fallback_pm(input_data: Dict[str, Any], agents: Dict[str, Any]) -> Dict[str, Any]:
    tech = agents.get("tech", {})
    fund = agents.get("fund", {})
    risk = agents.get("risk", {})
    data = agents.get("data", {})

    bull = bear = 0
    signal = tech.get("SIGNAL", "中性")
    if signal == "看涨":
        bull += 2
    elif signal == "看跌":
        bear += 2

    val = fund.get("VALUATION", "合理")
    growth = fund.get("GROWTH", "中")
    if val == "低估":
        bull += 2
    elif val == "高估":
        bear += 2
    elif val == "合理" and growth == "高":
        bull += 1

    rl = risk.get("RISK_LEVEL", "中")
    if rl == "低":
        bull += 1
    elif rl == "高":
        bear += 2

    trend = data.get("TREND", "震荡")
    if trend == "上涨":
        bull += 1
    elif trend == "下跌":
        bear += 1

    mom = data.get("MOMENTUM", "中")
    if mom == "强":
        bull += 1
    elif mom == "弱":
        bear += 1

    cashflow = fund.get("CASHFLOW", "一般")
    if cashflow == "承压":
        bear += 1
    elif cashflow == "健康":
        bull += 1

    if bull >= 5 and bear <= 1 and rl != "高":
        decision, conf = "买", min(88, 72 + bull)
    elif bear >= 5 and bull <= 1:
        decision, conf = "不买", min(85, 70 + bear)
    elif bull >= 4 and bull > bear + 1 and rl != "高":
        decision, conf = "买", 74
    elif bear >= 4 and bear > bull + 1:
        decision, conf = "不买", 72
    elif bull >= 3 and bull > bear:
        decision, conf = "买", 66
    elif bear >= 3 and bear > bull:
        decision, conf = "不买", 64
    else:
        decision, conf = "观", 52 + min(8, abs(bull - bear) * 2)

    reasons = [
        f"技术面{signal}",
        f"估值{val}·成长{growth}",
        f"风险{rl}级·趋势{trend}",
    ]
    risk_summary = risk.get("SUMMARY", "注意仓位与止损纪律")
    return {
        "internal": {
            "DECISION": decision,
            "CONFIDENCE": conf,
            "REASONING": f"规则评分 多{bull}/空{bear}",
            "KEY_FACTORS": reasons,
            "RISK_WARNING": risk_summary,
        },
        "user_display": {
            "DECISION": decision,
            "CONFIDENCE": conf,
            "REASONS": reasons,
            "RISK": risk_summary,
        },
        "_fallback": True,
    }


ProgressCallback = Callable[[str, str, int], None]

_STAGE_LABELS = {
    "data": "量化数据",
    "tech": "技术面",
    "fund": "基本面",
    "risk": "风险控制",
    "pm": "投资经理",
}
_STAGE_PROGRESS = {
    "data": 30,
    "tech": 45,
    "fund": 60,
    "risk": 75,
    "pm": 90,
}


def _emit_progress(
    on_progress: Optional[ProgressCallback],
    stage: str,
    message: str,
    progress: int,
) -> None:
    if on_progress:
        on_progress(stage, message, progress)


def run_pipeline(
    input_data: Dict[str, Any],
    on_progress: Optional[ProgressCallback] = None,
) -> Dict[str, Any]:
    status = check_hermes_ready()
    if not status["ready"]:
        raise RuntimeError(status.get("error") or "Hermes not ready")

    _emit_progress(on_progress, "agents", "四位专家并行分析中…", 15)

    agent = _create_agent()
    results: Dict[str, Any] = {}
    fallbacks: Dict[str, bool] = {}

    parallel = ["data", "tech", "fund", "risk"]
    with ThreadPoolExecutor(max_workers=config.AGENT_MAX_WORKERS) as pool:
        futures = {
            pool.submit(_run_agent, None, name, input_data, own_agent=True): name
            for name in parallel
        }
        for fut in as_completed(futures):
            name = futures[fut]
            parsed, fb = fut.result()
            results[name] = parsed
            fallbacks[name] = fb
            label = _STAGE_LABELS.get(name, name)
            pct = _STAGE_PROGRESS.get(name, 50)
            _emit_progress(on_progress, name, f"{label}分析完成", pct)

    pm_extra = {
        "DATA_AGENT": results.get("data"),
        "TECH_AGENT": results.get("tech"),
        "FUND_AGENT": results.get("fund"),
        "RISK_AGENT": results.get("risk"),
    }
    _emit_progress(on_progress, "pm", "投资经理综合研判中…", 82)
    pm, pm_fb = _run_agent(agent, "pm", input_data, pm_extra)
    results["pm"] = pm
    fallbacks["pm"] = pm_fb
    _emit_progress(on_progress, "pm", "投资经理研判完成", 90)

    try:
        agent.close()
    except Exception:
        pass

    return {"agents": results, "fallbacks": fallbacks}
