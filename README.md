<p align="center">
  <img src="pic/demo-maotai-buy.png" alt="智投多Agent" width="100%">
</p>

<h1 align="center">智投多Agent</h1>

<p align="center">
  <b>A 股多专家投研系统</b> — 量化 / 技术 / 基本面 / 风险四路并行，PM Agent 综合给出「买 / 观 / 不买」
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Flask-Web-000000?style=flat-square&logo=flask&logoColor=white" alt="Flask">
  <img src="https://img.shields.io/badge/LLM-DeepSeek-4D6BFE?style=flat-square" alt="DeepSeek">
  <img src="https://img.shields.io/badge/UI-Dark%20Dashboard-111111?style=flat-square" alt="UI">
  <img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="License">
</p>

<p align="center">
  <a href="#效果预览">效果预览</a> ·
  <a href="#核心能力">核心能力</a> ·
  <a href="#系统架构">系统架构</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#演示样本">演示样本</a> ·
  <a href="#免责声明">免责声明</a>
</p>

---

## 效果预览

### 并行分析中

四位专家同时工作，PM 最后汇总：

<p align="center">
  <img src="pic/demo-analyzing.png" alt="四位专家并行分析" width="90%">
</p>

### 决策：买

贵州茅台示例 — 技术 / 基本面 / 量化偏多，风险提示估值偏高：

<p align="center">
  <img src="pic/demo-maotai-buy.png" alt="贵州茅台 - 买" width="90%">
</p>

### 决策：观

五粮液示例 — 技术偏弱、基本面仍强，方向不清建议观望：

<p align="center">
  <img src="pic/demo-wuliangye-hold.png" alt="五粮液 - 观" width="90%">
</p>

### 决策：不买

隆基绿能示例 — 四专家高度一致偏空，置信度 86%：

<p align="center">
  <img src="pic/demo-longi-sell.png" alt="隆基绿能 - 不买" width="90%">
</p>

---

## 核心能力

| 能力 | 说明 |
|------|------|
| **五 Agent 投研流水线** | DATA / TECH / FUND / RISK 并行，PM 串行综合决策 |
| **一眼可读的结论** | 大字「买 / 观 / 不买」+ 置信度环 + 通俗理由与风险提示 |
| **数据到决策闭环** | Mock Tushare 七表 → 本地指标（MA / RSI / MACD 等）→ `INPUT_DATA` → Agent |
| **异步分析体验** | 开始分析后展示进度，轮询任务完成后整页渲染 |
| **报告分享** | 生成只读分享页（导出 PDF 预留） |

---

## 系统架构

```text
搜索股票
   │
   ▼
Mock Tushare（7 张核心表）
   │
   ▼
本地指标计算 → INPUT_DATA
   │
   ├──────────────┬──────────────┬──────────────┐
   ▼              ▼              ▼              ▼
 DATA_AGENT   TECH_AGENT    FUND_AGENT    RISK_AGENT
 （量化）      （技术面）     （基本面）     （风险）
   │              │              │              │
   └──────────────┴──────────────┴──────────────┘
                        │
                        ▼
                    PM_AGENT
                 买 / 观 / 不买
                        │
                        ▼
                 前端仪表盘渲染
```

代码入口：[`advisor/`](advisor/)（Flask 应用）。底层通过 Hermes `AIAgent` 调用 DeepSeek，**不改 Hermes 核心**。

---

## 快速开始

### 1. 环境

- Python 3.10+
- 已配置 DeepSeek API Key（写入 `HERMES_HOME/.env` 的 `DEEPSEEK_API_KEY`）

### 2. 启动

```powershell
# Windows
$env:HERMES_HOME = "d:\13519\Hermes\.hermes"   # 按你的实际路径修改
cd d:\13519\Hermes
.\venv\Scripts\python.exe advisor\app.py
```

```bash
# Linux / macOS
export HERMES_HOME="$HOME/.hermes"   # 或仓库内 .hermes/
cd /path/to/Hermes
python advisor/app.py
```

浏览器打开：**http://127.0.0.1:5000**

### 3. 验证

```bash
curl http://127.0.0.1:5000/api/health
```

期望看到 `"ready": true`，以及 `provider: deepseek`。

---

## 演示样本

| 代码 | 名称 | 场景 |
|------|------|------|
| `600519` | 贵州茅台 | 偏多 / **买** |
| `000858` | 五粮液 | 分歧 / **观** |
| `601012` | 隆基绿能 | 偏空 / **不买** |
| `000333` | 美的集团 | 看多样本 |
| `002594` | 比亚迪 | 分歧样本 |

在搜索框输入代码或名称 → **开始分析**。

---

## 项目结构

```text
advisor/                 # 投顾系统（本仓库重点）
  app.py                 # Flask 入口与 API
  config.py              # 端口、HERMES_HOME、缓存 TTL
  prompts/               # 五 Agent 角色 Prompt
  services/
    mock_tushare.py      # 模拟行情 / 财务
    indicators.py        # 本地技术指标
    hermes_agents.py     # DeepSeek Agent 封装
    pipeline.py          # 并行编排
    formatter.py         # 结果 → 前端 ViewModel
  templates/             # 仪表盘 UI
  static/js/app.js       # 搜索 / 分析 / 渲染
pic/                     # README 效果图
tests/advisor/           # 异步分享等测试
```

更多 API 说明见 [`advisor/README.md`](advisor/README.md)。

---

## 技术栈

- **前端**：Tailwind CSS、深色仪表盘、进度环与决策徽章
- **后端**：Flask、异步任务轮询
- **数据**：Mock Tushare（演示无需真实 Token）
- **AI**：Hermes `AIAgent` + DeepSeek（如 `deepseek-v4-flash`）

---

## 免责声明

本项目仅供学习与技术演示，**不构成任何投资建议**。股市有风险，决策请自行判断并咨询专业人士。

---

## License

MIT（继承上游开源许可；投顾业务代码见 `advisor/`）
