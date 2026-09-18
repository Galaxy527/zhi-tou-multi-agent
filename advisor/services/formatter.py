"""Format pipeline output for frontend ViewModel."""
from __future__ import annotations

from typing import Any, Dict, List


def _fmt_market_cap(val: float) -> str:
    if val >= 1e12:
        return f"{val / 1e12:.2f}万亿"
    if val >= 1e8:
        return f"{val / 1e8:.0f}亿"
    return f"{val:.0f}"


def _verdict_color(verdict: str) -> str:
    positive = (
        "买", "看涨", "看好", "低估", "积极", "趋势偏强", "强势", "可加仓", "低风险",
        "成长优良", "盈利强劲", "放量上攻",
    )
    negative = (
        "不买", "看跌", "高估", "高风险", "减仓", "警惕", "趋势偏弱", "承压",
        "亏损", "缩量走弱", "估值过高",
    )
    warning = ("观", "中性", "注意", "持有观望", "中", "合理", "风险可控", "震荡", "尚可")
    if any(k in verdict for k in positive):
        return "success"
    if any(k in verdict for k in negative):
        return "danger"
    if any(k in verdict for k in warning):
        return "warning"
    return "muted"


def _data_verdict(data: Dict[str, Any]) -> str:
    trend = data.get("TREND", "震荡")
    mom = data.get("MOMENTUM", "中")
    vol_sig = data.get("VOLUME_SIGNAL", "正常")
    if trend == "上涨" and mom == "强":
        return "强势上攻" if vol_sig == "放量" else "趋势偏强"
    if trend == "上涨":
        return "趋势偏强"
    if trend == "下跌" and mom == "弱":
        return "弱势下行"
    if trend == "下跌":
        return "趋势偏弱"
    if vol_sig == "放量":
        return "震荡放量"
    return "震荡整理"


def _data_summary(data: Dict[str, Any], fb: bool) -> str:
    parts = [
        f"趋势{data.get('TREND', '震荡')}",
        f"动量{data.get('MOMENTUM', '中')}",
        f"量能{data.get('VOLUME_SIGNAL', '正常')}",
        f"波动{data.get('VOLATILITY', '中')}",
    ]
    s = "，".join(parts)
    if fb or data.get("_fallback"):
        s += "（规则兜底）"
    return s


def _tech_verdict(tech: Dict[str, Any]) -> str:
    signal = tech.get("SIGNAL", "中性")
    ma = tech.get("MA_TREND", "纠缠")
    if signal == "看涨" and ma == "多头":
        return "强势看涨"
    if signal == "看跌" and ma == "空头":
        return "明显看跌"
    return signal


def _tech_summary(tech: Dict[str, Any], fb: bool) -> str:
    s = tech.get("SUMMARY") or f"均线{tech.get('MA_TREND', '纠缠')}，{tech.get('KEY_LEVEL', '盘整')}"
    if fb or tech.get("_fallback"):
        if "规则兜底" not in s:
            s += "（规则兜底）"
    return s


def _fund_verdict(fund: Dict[str, Any]) -> str:
    v = fund.get("VALUATION", "合理")
    growth = fund.get("GROWTH", "中")
    quality = fund.get("PROFIT_QUALITY", "一般")
    cashflow = fund.get("CASHFLOW", "一般")
    if v == "低估":
        return "低估看好"
    if v == "高估":
        return "估值过高"
    if growth == "高" and quality in ("优", "良"):
        return "成长优良"
    if growth == "低" or quality == "差" or cashflow == "承压":
        return "盈利承压"
    if v == "合理":
        return "估值尚可"
    return v


def _fund_summary(fund: Dict[str, Any], fb: bool) -> str:
    s = fund.get("SUMMARY") or (
        f"估值{fund.get('VALUATION')}，盈利{fund.get('PROFIT_QUALITY', '一般')}，"
        f"成长{fund.get('GROWTH')}，现金流{fund.get('CASHFLOW', '一般')}"
    )
    if fb or fund.get("_fallback"):
        if "规则兜底" not in s:
            s += "（规则兜底）"
    return s


def _risk_verdict(risk: Dict[str, Any]) -> str:
    level = risk.get("RISK_LEVEL", "中")
    vol_r = risk.get("VOLATILITY_RISK", "中")
    if level == "低":
        return "低风险"
    if level == "高":
        return "高风险"
    if vol_r == "高":
        return "波动偏大"
    return "风险可控"


def _risk_summary(risk: Dict[str, Any], fb: bool) -> str:
    s = risk.get("SUMMARY") or (
        f"整体{risk.get('RISK_LEVEL')}风险，估值风险{risk.get('VALUATION_RISK')}，"
        f"建议{risk.get('POSITION_ADVICE', '持有观望')}"
    )
    if fb or risk.get("_fallback"):
        if "规则兜底" not in s:
            s += "（规则兜底）"
    return s


def _confidence_subtitle(conf: int, fallbacks: Dict[str, bool], decision: str) -> str:
    fb_count = sum(1 for v in fallbacks.values() if v)
    if decision == "观":
        if conf < 58:
            return "多空交织，暂以观望为主"
        return "方向不够清晰，建议观望等待"
    if fb_count >= 2:
        return f"{4 - fb_count}位专家AI分析，其余规则兜底"
    if conf >= 80:
        return "4位专家意见高度一致"
    if conf >= 70:
        return "多数专家同向，结论较明确"
    if conf >= 60:
        return "专家大体同向，仍有分歧"
    return "专家意见存在分歧"


def format_response(
    stock_bundle: Dict[str, Any],
    input_data: Dict[str, Any],
    pipeline_result: Dict[str, Any],
) -> Dict[str, Any]:
    stock = stock_bundle["stock"]
    agents = pipeline_result["agents"]
    fallbacks = pipeline_result.get("fallbacks", {})
    data_a = agents.get("data", {})
    tech_a = agents.get("tech", {})
    fund_a = agents.get("fund", {})
    risk_a = agents.get("risk", {})
    pm = agents.get("pm", {})
    ud = pm.get("user_display", {})
    internal = pm.get("internal", {})

    decision = ud.get("DECISION", "观")
    confidence = int(ud.get("CONFIDENCE", 60))
    reasons: List[str] = ud.get("REASONS") or internal.get("KEY_FACTORS") or []
    risk_text = ud.get("RISK") or internal.get("RISK_WARNING", "")

    data_v = _data_verdict(data_a)
    tech_v = _tech_verdict(tech_a)
    fund_v = _fund_verdict(fund_a)
    risk_v = _risk_verdict(risk_a)

    stock_out: Dict[str, Any] = {
        "name": stock["name"],
        "ts_code": stock["ts_code"],
        "symbol": stock["symbol"],
        "price": stock["price"],
        "pct_chg": stock["pct_chg"],
        "industry": stock["industry"],
        "market_cap": _fmt_market_cap(stock["market_cap"]),
        "market_cap_raw": stock["market_cap"],
        "updated_at": stock.get("updated_at", ""),
        "avatar": stock["name"][0] if stock.get("name") else "?",
    }
    if stock_bundle.get("demo_label"):
        stock_out["demo_label"] = stock_bundle["demo_label"]
    if stock_bundle.get("profile_notes"):
        stock_out["profile_notes"] = stock_bundle["profile_notes"]

    return {
        "stock": stock_out,
        "decision": {
            "label": decision,
            "confidence": confidence,
            "subtitle": _confidence_subtitle(confidence, fallbacks, decision),
            "color": _verdict_color(decision),
        },
        "agents": {
            "data": {
                "title": "量化数据",
                "verdict": data_v,
                "summary": _data_summary(data_a, fallbacks.get("data", False)),
                "color": _verdict_color(data_v),
                "raw": data_a,
            },
            "tech": {
                "title": "技术面",
                "verdict": tech_v,
                "summary": _tech_summary(tech_a, fallbacks.get("tech", False)),
                "color": _verdict_color(tech_v),
                "raw": tech_a,
            },
            "fund": {
                "title": "基本面",
                "verdict": fund_v,
                "summary": _fund_summary(fund_a, fallbacks.get("fund", False)),
                "color": _verdict_color(fund_v),
                "raw": fund_a,
            },
            "risk": {
                "title": "风险控制",
                "verdict": risk_v,
                "summary": _risk_summary(risk_a, fallbacks.get("risk", False)),
                "color": _verdict_color(risk_v),
                "raw": risk_a,
            },
        },
        "pm": {
            "reasons": reasons,
            "reasons_text": "，".join(reasons) if reasons else "",
            "risk_warning": risk_text,
            "internal": internal,
            "user_display": ud,
        },
        "input_data": input_data,
        "fallbacks": fallbacks,
    }
