"""In-memory async analysis task store with progress tracking."""
from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from advisor import config


@dataclass
class AnalysisTask:
    task_id: str
    query: str
    status: str = "pending"  # pending | running | completed | failed
    progress: int = 0
    stage: str = "queued"
    message: str = "排队中…"
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    stages_done: List[str] = field(default_factory=list)

    def to_dict(self, *, include_result: bool = True) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "task_id": self.task_id,
            "query": self.query,
            "status": self.status,
            "progress": self.progress,
            "stage": self.stage,
            "message": self.message,
            "stages_done": list(self.stages_done),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        if include_result and self.status == "completed" and self.result is not None:
            payload["result"] = self.result
        if self.status == "failed" and self.error:
            payload["error"] = self.error
        return payload


class TaskStore:
    def __init__(self) -> None:
        self._tasks: Dict[str, AnalysisTask] = {}
        self._lock = threading.Lock()

    def _gc(self) -> None:
        cutoff = time.time() - config.TASK_TTL_SECONDS
        stale = [tid for tid, t in self._tasks.items() if t.updated_at < cutoff]
        for tid in stale:
            self._tasks.pop(tid, None)

    def create(self, query: str) -> AnalysisTask:
        with self._lock:
            self._gc()
            task = AnalysisTask(task_id=uuid.uuid4().hex, query=query)
            self._tasks[task.task_id] = task
            return task

    def get(self, task_id: str) -> Optional[AnalysisTask]:
        with self._lock:
            return self._tasks.get(task_id)

    def update(
        self,
        task_id: str,
        *,
        status: Optional[str] = None,
        progress: Optional[int] = None,
        stage: Optional[str] = None,
        message: Optional[str] = None,
        result: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
        stage_done: Optional[str] = None,
    ) -> Optional[AnalysisTask]:
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return None
            if status is not None:
                task.status = status
            if progress is not None:
                task.progress = max(0, min(100, progress))
            if stage is not None:
                task.stage = stage
            if message is not None:
                task.message = message
            if result is not None:
                task.result = result
            if error is not None:
                task.error = error
            if stage_done and stage_done not in task.stages_done:
                task.stages_done.append(stage_done)
            task.updated_at = time.time()
            return task


task_store = TaskStore()


def run_analysis_async(task_id: str, query: str, runner: Callable[[Callable], Dict[str, Any]]) -> None:
    """Run analysis in a background thread."""

    def _progress(stage: str, message: str, progress: int) -> None:
        stage_done = stage if stage in ("data", "tech", "fund", "risk", "pm", "done") else None
        task_store.update(
            task_id,
            status="running",
            stage=stage,
            message=message,
            progress=progress,
            stage_done=stage_done,
        )

    task_store.update(
        task_id,
        status="running",
        stage="data_load",
        message="加载行情与指标…",
        progress=5,
    )

    try:
        result = runner(_progress)
        task_store.update(
            task_id,
            status="completed",
            stage="done",
            message="分析完成",
            progress=100,
            result=result,
            stage_done="done",
        )
    except Exception as exc:
        task_store.update(
            task_id,
            status="failed",
            stage="error",
            message="分析失败",
            progress=100,
            error=str(exc),
        )


def spawn_analysis_task(query: str, runner: Callable[[Callable], Dict[str, Any]]) -> AnalysisTask:
    task = task_store.create(query)
    thread = threading.Thread(
        target=run_analysis_async,
        args=(task.task_id, query, runner),
        daemon=True,
        name=f"advisor-analyze-{task.task_id[:8]}",
    )
    thread.start()
    return task
