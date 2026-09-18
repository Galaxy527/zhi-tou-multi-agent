"""Persisted shareable analysis reports."""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from advisor import config

_REPORTS_DIR = config.CACHE_DIR / "reports"


def _ensure_dir() -> Path:
    _REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    return _REPORTS_DIR


def _gc() -> None:
    cutoff = time.time() - config.REPORT_TTL_SECONDS
    for path in _REPORTS_DIR.glob("*.json"):
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink(missing_ok=True)
        except OSError:
            pass


def create_share(report: Dict[str, Any]) -> Dict[str, str]:
    _ensure_dir()
    _gc()
    raw = json.dumps(report, ensure_ascii=False)
    if len(raw.encode("utf-8")) > config.REPORT_MAX_BYTES:
        raise ValueError("报告过大，无法分享")

    share_id = uuid.uuid4().hex[:12]
    payload = {
        "share_id": share_id,
        "created_at": time.time(),
        "report": report,
    }
    path = _REPORTS_DIR / f"{share_id}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return {"share_id": share_id, "path": f"/share/{share_id}"}


def get_share(share_id: str) -> Optional[Dict[str, Any]]:
    if not share_id or not share_id.isalnum():
        return None
    path = _REPORTS_DIR / f"{share_id}.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    created = float(data.get("created_at", 0))
    if time.time() - created > config.REPORT_TTL_SECONDS:
        path.unlink(missing_ok=True)
        return None
    return data
