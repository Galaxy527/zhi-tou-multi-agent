"""Advisor Flask app configuration."""
from __future__ import annotations

import os
from pathlib import Path

# Hermes repo root (parent of advisor/)
HERMES_REPO_ROOT = Path(__file__).resolve().parent.parent

# Profile-aware Hermes home — defaults to repo .hermes/ (runtime, not source)
_DEFAULT_HERMES_HOME = HERMES_REPO_ROOT / ".hermes"
HERMES_HOME = Path(os.environ.get("HERMES_HOME", str(_DEFAULT_HERMES_HOME)))

# Flask
HOST = os.environ.get("ADVISOR_HOST", "127.0.0.1")
PORT = int(os.environ.get("ADVISOR_PORT", "5000"))
DEBUG = os.environ.get("ADVISOR_DEBUG", "0") == "1"

# AI
DEFAULT_PROVIDER = "deepseek"
DEFAULT_MODEL = "deepseek-v4-flash"

# Agent parallelism
AGENT_MAX_WORKERS = 4
AGENT_RETRY_ONCE = True

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

# Async analysis tasks
TASK_TTL_SECONDS = int(os.environ.get("ADVISOR_TASK_TTL", str(3600)))
TASK_POLL_INTERVAL_MS = int(os.environ.get("ADVISOR_POLL_MS", "1500"))
CACHE_DIR = Path(__file__).resolve().parent / "cache"

# Shared reports
REPORT_TTL_SECONDS = int(os.environ.get("ADVISOR_REPORT_TTL", str(7 * 24 * 3600)))
REPORT_MAX_BYTES = int(os.environ.get("ADVISOR_REPORT_MAX_BYTES", str(512 * 1024)))

# Analysis result cache (0 = disabled; same query within TTL skips LLM re-run)
ANALYSIS_CACHE_TTL = int(os.environ.get("ADVISOR_ANALYSIS_CACHE_TTL", "0"))
