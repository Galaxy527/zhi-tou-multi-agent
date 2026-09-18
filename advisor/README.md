# 智投多Agent 投研系统

基于 Hermes `AIAgent` 的 A 股多专家投研 Flask 应用。

## 启动

```powershell
$env:HERMES_HOME = "d:\13519\Hermes\.hermes"
cd d:\13519\Hermes
.\venv\Scripts\python.exe advisor\app.py
```

浏览器访问 http://127.0.0.1:5000

## API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | Hermes / DeepSeek 就绪状态 |
| GET | `/api/stocks/search?q=` | 股票搜索（自动补全） |
| POST | `/api/analyze` | 异步分析，返回 `task_id` |
| GET | `/api/analyze/<task_id>` | 轮询进度与结果 |
| POST | `/api/analyze?sync=1` | 同步分析（阻塞，兼容旧客户端） |
| POST | `/api/reports/share` | 生成分享链接 |
| GET | `/api/reports/<share_id>` | 分享报告 JSON |
| GET | `/share/<share_id>` | 只读分享页面 |

## 配置

环境变量（可选）：

- `HERMES_HOME` — Hermes 配置目录
- `ADVISOR_HOST` / `ADVISOR_PORT` — 监听地址
- `ADVISOR_TASK_TTL` — 异步任务保留秒数（默认 3600）
- `ADVISOR_REPORT_TTL` — 分享报告保留秒数（默认 7 天）
- `ADVISOR_ANALYSIS_CACHE_TTL` — 同股票短时缓存秒数（默认 300）

API Key 配置在 `$HERMES_HOME/.env` 的 `DEEPSEEK_API_KEY`。

## 架构

```
mock_tushare → indicators → 4 并行 Agent → PM Agent → formatter
```

数据为本地 Mock（无需 Tushare 权限）。五位 Agent 通过 Hermes `AIAgent` 调用 DeepSeek，失败时规则兜底。

## 演示样本股

| 代码 | 名称 | 标签 | 预期结论 |
|------|------|------|----------|
| 000333 | 美的集团 | 看多样本 | 偏多 / 买 |
| 601012 | 隆基绿能 | 看空样本 | 偏空 / 不买 |
| 600519 | 贵州茅台 | — | 中性偏多 / 观 |
| 002594 | 比亚迪 | — | 分歧 / 观或不买 |

分析缓存默认关闭（`ADVISOR_ANALYSIS_CACHE_TTL=0`），每次分析都会重新调用 AI。
