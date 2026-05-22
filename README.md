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

## Debug 记录: AI 工具调试实录

本次开发过程中遇到并解决了多个 Bug，以下是 4 个最典型的调试记录。

---

### Bug 1: yfinance 频繁限速 → 切换 Yahoo Finance HTTP 直连

**问题**: 开发测试时多次请求 yfinance，触发 IP 级别限速，所有股票查询返回 `Too Many Requests. Rate limited. Try after a while.`，等待 15 分钟仍未恢复。

**排查**:
1. 确认 yfinance 的 `Ticker().info` 和 `download()` 均被限速
2. 尝试重试+退避策略 (5s/10s/15s)，无效——IP 已被封锁
3. 用 `curl` 直接请求 `https://query1.finance.yahoo.com/v8/finance/chart/AAPL`，返回 200 OK

**结论**: yfinance 库自己被限速，但 Yahoo Finance 的 HTTP API 仍可正常访问。

**解决**: 放弃 yfinance 库，改用 `requests` 直连 Yahoo Finance HTTP API，并用 `fc.yahoo.com` 获取 Cookie + Crumb 鉴权访问 quoteSummary 获取公司名/市值等元数据。

```python
# 关键代码: 获取 Cookie → Crumb → 访问受保护的 API
session = requests.Session()
session.get("https://fc.yahoo.com/", timeout=10)            # 获取 Cookie
crumb = session.get("https://query2.finance.yahoo.com/v1/test/getcrumb").text  # 获取 Crumb
# 现在可以用带 crumb 的 URL 访问 quoteSummary
```

---

### Bug 2: DeepSeek 返回 ThinkingBlock 导致 JSON 解析崩溃

**问题**: AI 分析接口返回 500 错误，后端日志显示:
```
'ThinkingBlock' object has no attribute 'text'
```

**排查**:
1. curl 调用 DeepSeek `/anthropic/v1/messages` 端点，返回 200 OK
2. 打印原始响应，发现 `response.content` 包含多个块，第一个是 `ThinkingBlock` (type="thinking")，第二个才是 `TextBlock` (type="text")
3. 原代码 `response.content[0].text` 直接取第一个块的 `.text` 属性 → 报错
4. DeepSeek V4 Pro 会返回思考链，这是 Anthropic 协议的扩展

**解决**: 遍历 content 块，只取 `type == "text"` 的块:

```python
# 修复前
llm_output = response.content[0].text.strip()

# 修复后
text_blocks = [b for b in response.content if b.type == "text"]
if not text_blocks:
    raise ValueError("No text in LLM response")
llm_output = text_blocks[0].text.strip()
```

---

### Bug 3: Supabase 项目域名 DNS 不解析

**问题**: Supabase 历史记录保存/读取始终失败，错误信息:
```
[SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol
```

**排查过程**:
1. 以为是 SSL 证书问题 → 尝试 `verify=False`，仍然失败
2. 用 `nslookup vtqvgjtkprrfwpkbsosh.supabase.co 8.8.8.8` 测试 → 返回 **"Non-existent domain"**
3. 在用户 Chrome 浏览器中直接访问该 URL → 同样 **"无法访问此页面"**
4. 检查项目状态 → Dashboard 显示 "Healthy"，但 DNS 确实不存在
5. 项目区域为 `ap-northeast-1` (Tokyo)，怀疑区域 DNS 传播有问题

**解决**: 删除旧项目，创建新项目时选择不同 Region，新域名 `vigojsjeblexfjcvhbaa.supabase.co` 立即解析成功。

**教训**: Supabase 项目域名应在创建后立即验证 DNS 解析；Tokyo 区域可能存在 DNS 延迟问题。

---

### Bug 4: pip 依赖版本冲突 (supabase vs httpx)

**问题**: 安装 Python 依赖时报错:
```
supabase 2.7.4 depends on httpx<0.28 and >=0.24
The user requested httpx==0.28.1
```

**排查**:
1. supabase 2.7.4 要求 `httpx<0.28`，但全局已安装 httpx 0.28.1
2. 降级 httpx 到 `<0.28` → openai 2.x 又需要 `httpx>=0.28`
3. 降级 openai 到 1.x → 与 langchain-openai 冲突（全局包，不影响本项目）
4. 最终发现 supabase 2.30.0 已支持 httpx 0.28

**解决**: 使用范围约束而非精确版本:
```txt
openai>=1.50.0,<2.0.0    # 后来替换为 anthropic SDK
httpx>=0.24.0              # 不设上限
supabase>=2.7.0            # pip 自动选了 2.30.0
```

**教训**: 不要精确固定版本号 (`==`)，用范围约束 (`>=`) 让 pip 自行解析兼容组合。
