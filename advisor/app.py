"""Flask entry point for 智投多Agent 投研系统."""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Bootstrap Hermes before any advisor imports that touch run_agent
_REPO = Path(__file__).resolve().parent.parent
os.environ.setdefault("HERMES_HOME", str(_REPO / ".hermes"))
for _p in (str(_REPO), str(_REPO / "advisor")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from flask import Flask, jsonify, render_template, request

from advisor import config
from advisor.services import hermes_agents, mock_tushare, pipeline, report_store, tasks

app = Flask(
    __name__,
    template_folder=str(Path(__file__).parent / "templates"),
    static_folder=str(Path(__file__).parent / "static"),
)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/share/<share_id>")
def share_page(share_id: str):
    data = report_store.get_share(share_id)
    if not data:
        return render_template("share.html", share_id=share_id, report=None), 404
    return render_template("share.html", share_id=share_id, report=data.get("report"))


@app.route("/api/health")
def health():
    hermes = hermes_agents.check_hermes_ready()
    return jsonify({"status": "ok", "hermes": hermes})


@app.route("/api/data/status")
def data_status():
    return jsonify(mock_tushare.get_data_status())


@app.route("/api/data/sync", methods=["POST"])
def data_sync():
    return jsonify(mock_tushare.sync_all())


@app.route("/api/stocks/search")
def stocks_search():
    q = request.args.get("q", "")
    return jsonify({"results": pipeline.search_stocks(q)})


def _run_with_progress(query: str, on_progress):
    return pipeline.analyze_stock(query, on_progress=on_progress)


@app.route("/api/analyze", methods=["POST"])
def analyze():
    body = request.get_json(silent=True) or {}
    query = (body.get("query") or "").strip()
    if not query:
        return jsonify({"error": "query is required"}), 400

    sync = request.args.get("sync") == "1" or body.get("wait") is True

    if sync:
        try:
            result = pipeline.analyze_stock(query)
            return jsonify(result)
        except RuntimeError as exc:
            return jsonify({"error": str(exc)}), 503
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404
        except Exception as exc:
            return jsonify({"error": f"分析失败: {exc}"}), 500

    try:
        task = tasks.spawn_analysis_task(
            query,
            lambda on_progress: _run_with_progress(query, on_progress),
        )
        return jsonify(
            {
                "task_id": task.task_id,
                "status": task.status,
                "poll_url": f"/api/analyze/{task.task_id}",
                "poll_interval_ms": config.TASK_POLL_INTERVAL_MS,
            }
        )
    except Exception as exc:
        return jsonify({"error": f"任务创建失败: {exc}"}), 500


@app.route("/api/analyze/<task_id>")
def analyze_status(task_id: str):
    task = tasks.task_store.get(task_id)
    if not task:
        return jsonify({"error": "任务不存在或已过期"}), 404
    return jsonify(task.to_dict())


@app.route("/api/reports/share", methods=["POST"])
def reports_share():
    body = request.get_json(silent=True) or {}
    report = body.get("report")
    task_id = (body.get("task_id") or "").strip()

    if not report and task_id:
        task = tasks.task_store.get(task_id)
        if not task or task.status != "completed" or not task.result:
            return jsonify({"error": "任务未完成或不存在"}), 400
        report = task.result

    if not report or not isinstance(report, dict):
        return jsonify({"error": "report or task_id is required"}), 400

    try:
        meta = report_store.create_share(report)
        url = request.host_url.rstrip("/") + meta["path"]
        return jsonify({"share_id": meta["share_id"], "url": url, "path": meta["path"]})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 413
    except Exception as exc:
        return jsonify({"error": f"分享失败: {exc}"}), 500


@app.route("/api/reports/<share_id>")
def reports_get(share_id: str):
    data = report_store.get_share(share_id)
    if not data:
        return jsonify({"error": "报告不存在或已过期"}), 404
    return jsonify(data)


if __name__ == "__main__":
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
