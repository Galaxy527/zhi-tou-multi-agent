"""Advisor async analysis and share report tests."""
import time
from unittest.mock import patch

import pytest


@pytest.fixture
def advisor_env(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / ".hermes"))
    import advisor.config as cfg

    cfg.CACHE_DIR = tmp_path / "cache"
    cfg.REPORT_TTL_SECONDS = 3600
    cfg.TASK_TTL_SECONDS = 3600
    return tmp_path


FAKE_RESULT = {
    "stock": {
        "name": "测试",
        "ts_code": "000001.SZ",
        "price": 10,
        "pct_chg": 1,
        "industry": "银行",
        "market_cap": "1亿",
        "updated_at": "now",
    },
    "decision": {"label": "观", "confidence": 60, "color": "warning", "subtitle": ""},
    "agents": {
        "data": {"verdict": "震荡", "summary": "mock", "color": "muted"},
        "tech": {"verdict": "中性", "summary": "mock", "color": "muted"},
        "fund": {"verdict": "合理", "summary": "mock", "color": "muted"},
        "risk": {"verdict": "中", "summary": "mock", "color": "muted"},
    },
    "pm": {"reasons": ["测试"], "reasons_text": "测试", "risk_warning": "注意风险"},
}


def test_report_store_roundtrip(advisor_env):
    from advisor.services import report_store

    report = {"stock": {"name": "贵州茅台", "ts_code": "600519.SH"}}
    meta = report_store.create_share(report)
    assert meta["share_id"]
    loaded = report_store.get_share(meta["share_id"])
    assert loaded["report"]["stock"]["name"] == "贵州茅台"


def test_task_store_lifecycle(advisor_env):
    from advisor.services.tasks import task_store

    task = task_store.create("600519")
    assert task.status == "pending"
    task_store.update(task.task_id, status="running", progress=50, stage="tech", message="技术面")
    updated = task_store.get(task.task_id)
    assert updated.status == "running"
    assert updated.progress == 50


def test_analyze_async_poll(advisor_env):
    from advisor.app import app

    client = app.test_client()
    with patch("advisor.services.pipeline.analyze_stock", return_value=FAKE_RESULT):
        resp = client.post("/api/analyze", json={"query": "600519"})
        assert resp.status_code == 200
        task_id = resp.get_json()["task_id"]

        data = None
        for _ in range(30):
            poll = client.get(f"/api/analyze/{task_id}")
            data = poll.get_json()
            if data.get("status") == "completed":
                break
            time.sleep(0.05)
        assert data is not None
        assert data["status"] == "completed"
        assert data["result"]["stock"]["name"] == "测试"


def test_reports_share_api(advisor_env):
    from advisor.app import app

    client = app.test_client()
    resp = client.post("/api/reports/share", json={"report": FAKE_RESULT})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["share_id"]
    assert "/share/" in body["url"]

    get_resp = client.get(f"/api/reports/{body['share_id']}")
    assert get_resp.status_code == 200
    assert get_resp.get_json()["report"]["stock"]["name"] == "测试"
