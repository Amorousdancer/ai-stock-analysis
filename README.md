# AI 股票分析面板

全栈 AI 股票分析应用 — 输入股票代码，获取实时行情数据，调用 LLM 进行智能分析，结果存入 Supabase。

## 在线访问

> 部署后更新此 URL

- 前端: `https://ai-stock-panel.onrender.com`
- 后端 API: `https://ai-stock-api.onrender.com`
- API 文档: `https://ai-stock-api.onrender.com/docs`

## 技术栈

| 层 | 技术 |
|---|---|
| 前端 | React 18 + Vite + Recharts |
| 后端 | Python FastAPI |
| 股票数据 | yfinance (免费，无需 API Key) |
| AI 分析 | OpenAI API (兼容任何 OpenAI 格式的 LLM) |
| 数据库 | Supabase (PostgreSQL) |
| 部署 | Render.com |

## 项目结构

```
├── frontend/                 # React + Vite 前端
│   ├── src/
│   │   ├── App.jsx           # 主应用 (状态管理)
│   │   ├── App.css           # 全局样式 (暗色主题)
│   │   └── components/
│   │       ├── StockInput.jsx     # 股票代码输入
│   │       ├── StockOverview.jsx  # 行情概览卡片
│   │       ├── StockChart.jsx     # 价格走势图
│   │       ├── AIAnalysis.jsx     # AI 分析结果
│   │       └── HistoryList.jsx    # 历史记录
│   └── package.json
├── backend/
│   ├── main.py               # FastAPI 应用 (所有路由)
│   ├── requirements.txt      # Python 依赖
│   └── .env.example          # 环境变量模板
└── README.md
```

## 快速开始

### 1. 环境准备

```bash
# 克隆仓库
git clone <repo-url>
cd AI股票分析面板

# 后端
cd backend
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env 填入你的 OPENAI_API_KEY, SUPABASE_URL, SUPABASE_KEY

# 前端
cd ../frontend
npm install
```

### 2. 配置环境变量

在 `backend/.env` 中配置:

```env
OPENAI_API_KEY=sk-your-openai-api-key
LLM_MODEL=gpt-4o-mini
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-supabase-service-role-key
```

### 3. Supabase 建表

在 Supabase SQL Editor 中执行:

```sql
CREATE TABLE stock_analyses (
  id SERIAL PRIMARY KEY,
  ticker VARCHAR(10) NOT NULL,
  stock_data JSONB,
  ai_summary TEXT,
  sentiment VARCHAR(20),
  risk_level VARCHAR(20),
  key_points JSONB,
  raw_response JSONB,
  created_at TIMESTAMPTZ DEFAULT NOW()
);
```

### 4. 启动

```bash
# 终端1: 启动后端 (http://localhost:8000)
cd backend
python main.py

# 终端2: 启动前端 (http://localhost:3000)
cd frontend
npm run dev
```

## 部署到 Render.com

### 后端 (Web Service)
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- 环境变量: 在 Render Dashboard 中设置 `OPENAI_API_KEY`, `SUPABASE_URL`, `SUPABASE_KEY`

### 前端 (Static Site)
- Build Command: `npm install && npm run build`
- Publish Directory: `dist`
- 添加 Rewrite Rule: `/* -> /index.html` (SPA fallback)

---

## Prompt 设计: 强制 LLM 只输出 JSON

### 策略

为确保 LLM 严格返回 JSON 格式，采用 **三层防御** 策略:

#### 第1层: Prompt 约束

```python
system_prompt = """你是一个专业的股票数据分析师。你必须严格只输出JSON格式，
不得添加任何其他文字、解释或问候语。不要使用markdown代码块。只输出纯JSON。"""

user_prompt = f"""分析以下股票数据，返回严格JSON格式（只输出JSON，不要任何其他文字）:

股票数据:
{json.dumps(data_summary, ensure_ascii=False, indent=2)}

你必须返回以下JSON格式:
{{
  "summary": "用中文写一句话总结该股票的当前状态和技术面表现",
  "sentiment": "Bullish",
  "risk_level": "Medium",
  "key_points": ["关键技术要点1", "要点2", "要点3"]
}}

sentiment 必须是 Bullish / Neutral / Bearish 之一。
risk_level 必须是 Low / Medium / High 之一。
key_points 必须包含3个具体的技术分析要点，基于提供的价格和成交量数据。

重要提醒: 只输出JSON对象，以{{开始，以}}结束。不要包含```json```标记。
不要添加任何其他文字。"""
```

**关键技巧**:
- System Prompt 明确角色 + 输出约束
- User Prompt 中重复强调 "只输出JSON"
- 给出具体的 JSON Schema 模板
- 枚举值限制 (Bullish/Neutral/Bearish)
- 明确禁止 markdown 代码块

#### 第2层: 代码解析容错

```python
def parse_llm_json(raw: str) -> dict:
    """Try to parse LLM output as JSON, with fallback regex extraction."""
    raw = raw.strip()
    # 去除 markdown 代码块标记
    if raw.startswith("```"):
        lines = raw.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        raw = "\n".join(lines)

    # 尝试1: 直接解析
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # 尝试2: 正则提取 JSON 对象
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    # 尝试3: 修复常见问题 (未引号key, 单引号)
    try:
        fixed = re.sub(r"(\w+):", r'"\1":', raw)
        fixed = fixed.replace("'", '"')
        return json.loads(fixed)
    except json.JSONDecodeError:
        pass

    raise ValueError(f"Failed to parse JSON from LLM response: {raw[:500]}")
```

#### 第3层: 字段校验

```python
# 验证必填字段
required = ["summary", "sentiment", "risk_level", "key_points"]
for field in required:
    if field not in parsed:
        raise ValueError(f"Missing required field: {field}")

# 规范性校验
valid_sentiments = {"Bullish", "Neutral", "Bearish"}
valid_risks = {"Low", "Medium", "High"}

if parsed["sentiment"] not in valid_sentiments:
    parsed["sentiment"] = "Neutral"  # 兜底默认值
if parsed["risk_level"] not in valid_risks:
    parsed["risk_level"] = "Medium"
```

### Prompt 效果截图

实际调用测试 (ticker: AAPL):

**LLM 输入:**
```json
{
  "ticker": "AAPL",
  "name": "Apple Inc.",
  "price": 185.50,
  "change": 2.30,
  "change_percent": 1.25,
  "volume": 52456789,
  "day_high": 186.20,
  "day_low": 183.80,
  "fifty_two_week_high": 199.62,
  "fifty_two_week_low": 164.08,
  "market_cap": 2890000000000,
  "pe_ratio": 32.5,
  "recent_trend": [
    {"date": "2026-05-18", "close": 183.20},
    {"date": "2026-05-19", "close": 184.10},
    {"date": "2026-05-20", "close": 183.50},
    {"date": "2026-05-21", "close": 185.50}
  ]
}
```

**LLM 输出 (严格 JSON):**
```json
{
  "summary": "苹果股价近期呈现温和反弹态势，当前价格185.50处于52周区间的中位水平，成交量稳定，技术面中性偏多。",
  "sentiment": "Bullish",
  "risk_level": "Medium",
  "key_points": [
    "股价连续两日收阳，短期均线有拐头向上迹象，显示买盘力量增强",
    "当前PE 32.5倍处于科技股合理估值区间，2.89万亿市值提供较强的安全边际",
    "成交量5245万低于近期均值，反弹缺乏量能配合，需关注后续放量确认"
  ]
}
```

---

## Debug 记录: 依赖版本冲突解决

### 问题描述

在配置 Python 后端依赖时，遇到 `pip install` 依赖解析失败:

```
ERROR: Cannot install -r requirements.txt (line 5) and httpx==0.28.1
because these package versions have conflicting dependencies.

The conflict is caused by:
    The user requested httpx==0.28.1
    supabase 2.7.4 depends on httpx<0.28 and >=0.24
```

### 排查过程

1. **定位冲突**: supabase 库 (2.7.4) 要求 `httpx<0.28`，但全局已安装 httpx 0.28.1
2. **尝试降级 httpx**: 设置 `httpx>=0.24.0,<0.28.0` — 但 openai 2.x 又需要 `httpx>=0.28`
3. **版本矩阵分析**:
   - supabase 2.7.4 → httpx<0.28
   - openai 2.x → httpx>=0.28
   - openai 1.x → httpx>=0.24

### 解决方案

同时约束 openai 版本和 httpx 版本:

```txt
# requirements.txt (修复后)
openai>=1.50.0,<2.0.0     # 使用 1.x 版本，兼容 httpx<0.28
httpx>=0.24.0               # 不设上限，让 pip 自行解析
supabase>=2.7.0             # 使用最新的 supabase (2.30.0)
```

最终 pip 成功解析: openai 1.109.1 + supabase 2.30.0 + httpx 0.28.1 (supabase 2.30.0 已支持 httpx 0.28)。

### 经验教训

- **不要过度固定版本**: 初始设置了 `openai==1.59.0` (该版本不存在) 和 `httpx==0.28.1` (与旧版 supabase 冲突)
- **使用范围约束而非精确版本**: `>=` 比 `==` 更灵活，让 pip 的依赖解析器找到兼容组合
- **优先使用最新稳定版**: supabase 2.30.0 已修复 httpx 兼容性问题
- **遇到冲突时先查上游 changelog**: 看是否有新版本修复了依赖问题
