import os
import re
import json
import logging
from datetime import datetime, timedelta
from typing import Optional

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from anthropic import Anthropic
from pydantic import BaseModel
from supabase import create_client, Client

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="AI Stock Analysis API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Clients ---
llm_api_key = os.getenv("LLM_API_KEY", "sk-placeholder")
llm_base_url = os.getenv("LLM_BASE_URL", "")
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-6")

anthropic_kwargs = {"api_key": llm_api_key}
if llm_base_url:
    anthropic_kwargs["base_url"] = llm_base_url
anthropic_client = Anthropic(**anthropic_kwargs)

supabase: Optional[Client] = None
supabase_url = os.getenv("SUPABASE_URL")
supabase_key = os.getenv("SUPABASE_KEY")
if supabase_url and supabase_key:
    supabase = create_client(supabase_url, supabase_key)


# --- In-memory cache for stock data (avoids rate limits on repeat queries) ---
stock_cache: dict = {}
CACHE_TTL = timedelta(minutes=5)


# --- Pydantic Models ---
class AnalyzeRequest(BaseModel):
    ticker: str
    stock_data: dict


class HistorySaveRequest(BaseModel):
    ticker: str
    stock_data: dict
    ai_summary: str
    sentiment: str
    risk_level: str
    key_points: list
    raw_response: dict


# --- Yahoo Finance direct HTTP client (bypasses yfinance rate limits) ---
YAHOO_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}


def get_yahoo_session():
    """Create a requests Session with Yahoo cookie + crumb for authenticated API access."""
    session = requests.Session()
    session.headers.update(YAHOO_HEADERS)
    try:
        # Get cookie from fc.yahoo.com
        session.get("https://fc.yahoo.com/", timeout=10)
        # Get crumb
        crumb_resp = session.get("https://query2.finance.yahoo.com/v1/test/getcrumb", timeout=10)
        crumb = crumb_resp.text.strip()
        return session, crumb
    except Exception:
        return session, None


def fetch_yahoo_stock(ticker: str) -> Optional[dict]:
    """Fetch stock data directly from Yahoo Finance HTTP API."""
    ticker = ticker.upper()
    logger.info(f"Fetching stock data for {ticker} via Yahoo HTTP API")

    session, crumb = get_yahoo_session()

    # Fetch chart data (price + history)
    chart_url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=3mo&interval=1d"
    chart_resp = session.get(chart_url, timeout=15)

    if chart_resp.status_code != 200:
        logger.warning(f"Yahoo chart API returned {chart_resp.status_code} for {ticker}")
        return None

    chart_json = chart_resp.json()
    result = chart_json.get("chart", {}).get("result", [])
    if not result:
        return None

    meta = result[0]["meta"]
    quotes = result[0]["indicators"]["quote"][0]
    timestamps = result[0]["timestamp"]

    current_price = meta.get("regularMarketPrice", 0)
    previous_close = meta.get("previousClose", current_price)
    change = current_price - previous_close if previous_close else 0
    change_percent = (change / previous_close * 100) if previous_close else 0

    # Build chart data
    chart_items = []
    for i, ts in enumerate(timestamps):
        date_str = datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
        close_val = quotes.get("close", [None])[i]
        if close_val is None:
            continue
        chart_items.append({
            "date": date_str,
            "open": round(quotes["open"][i], 2) if quotes.get("open") and quotes["open"][i] is not None else None,
            "high": round(quotes["high"][i], 2) if quotes.get("high") and quotes["high"][i] is not None else None,
            "low": round(quotes["low"][i], 2) if quotes.get("low") and quotes["low"][i] is not None else None,
            "close": round(close_val, 2),
            "volume": int(quotes["volume"][i]) if quotes.get("volume") and quotes["volume"][i] is not None else 0,
        })

    # Fetch metadata from quoteSummary using crumb
    name = ticker
    market_cap = 0
    pe_ratio = None
    day_high = meta.get("regularMarketDayHigh", 0) or 0
    day_low = meta.get("regularMarketDayLow", 0) or 0
    fifty_two_week_high = 0
    fifty_two_week_low = 0

    if crumb:
        try:
            summary_url = (
                f"https://query2.finance.yahoo.com/v10/finance/quoteSummary/{ticker}"
                f"?modules=price,summaryDetail,defaultKeyStatistics&crumb={crumb}"
            )
            summary_resp = session.get(summary_url, timeout=10)
            if summary_resp.status_code == 200:
                summary_data = summary_resp.json()
                summary_result = summary_data.get("quoteSummary", {}).get("result", [])
                if summary_result:
                    s = summary_result[0]
                    price_mod = s.get("price", {})
                    name = price_mod.get("longName") or price_mod.get("shortName") or ticker
                    day_high = price_mod.get("regularMarketDayHigh", {}).get("raw", day_high)
                    day_low = price_mod.get("regularMarketDayLow", {}).get("raw", day_low)

                    summary_mod = s.get("summaryDetail", {})
                    fifty_two_week_high = summary_mod.get("fiftyTwoWeekHigh", {}).get("raw", 0) or 0
                    fifty_two_week_low = summary_mod.get("fiftyTwoWeekLow", {}).get("raw", 0) or 0

                    stats_mod = s.get("defaultKeyStatistics", {})
                    market_cap = stats_mod.get("marketCap", {}).get("raw", 0) or 0
                    pe_ratio = stats_mod.get("trailingPE", {}).get("raw")
        except Exception as e:
            logger.warning(f"Failed to fetch quoteSummary for {ticker}: {e}")

    volume = meta.get("regularMarketVolume", 0) or 0

    return {
        "ticker": ticker,
        "name": name,
        "price": round(current_price, 2),
        "change": round(change, 2),
        "change_percent": round(change_percent, 2),
        "volume": volume,
        "day_high": day_high,
        "day_low": day_low,
        "fifty_two_week_high": fifty_two_week_high,
        "fifty_two_week_low": fifty_two_week_low,
        "market_cap": market_cap,
        "pe_ratio": pe_ratio,
        "chart_data": chart_items,
    }


# --- Helpers ---
def parse_llm_json(raw: str) -> dict:
    """Try to parse LLM output as JSON, with fallback regex extraction."""
    raw = raw.strip()
    # Remove markdown code fences if present
    if raw.startswith("```"):
        lines = raw.split("\n")
        # Remove first line (```json or ```) and last line (```)
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        raw = "\n".join(lines)

    # Attempt 1: direct parse
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Attempt 2: regex extract JSON object
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    # Attempt 3: try to fix common issues (unquoted keys, single quotes)
    try:
        fixed = re.sub(r"(\w+):", r'"\1":', raw)
        fixed = fixed.replace("'", '"')
        return json.loads(fixed)
    except json.JSONDecodeError:
        pass

    raise ValueError(f"Failed to parse JSON from LLM response: {raw[:500]}")


# --- Routes ---
@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/stock/{ticker}")
async def get_stock_data(ticker: str):
    """Fetch stock data using Yahoo Finance direct HTTP API (with cache)."""
    cache_key = ticker.upper()

    if cache_key in stock_cache:
        cached_data, cached_time = stock_cache[cache_key]
        if datetime.now() - cached_time < CACHE_TTL:
            logger.info(f"Returning cached data for {cache_key}")
            return cached_data

    tickers_to_try = [ticker.upper()]

    if ticker.isdigit() and len(ticker) == 6:
        if ticker.startswith(("0", "3")):
            tickers_to_try = [f"{ticker}.SZ"]
        elif ticker.startswith("6"):
            tickers_to_try = [f"{ticker}.SS"]

    last_error = None
    for try_ticker in tickers_to_try:
        try:
            result = fetch_yahoo_stock(try_ticker)
            if result is None:
                last_error = f"No data found for ticker: {ticker}"
                continue

            stock_cache[cache_key] = (result, datetime.now())
            return result
        except HTTPException:
            raise
        except Exception as e:
            last_error = str(e)
            logger.warning(f"Error for {try_ticker}: {e}")
            continue

    raise HTTPException(status_code=500, detail=last_error or "Unknown error")


@app.post("/api/analyze")
async def analyze_stock(req: AnalyzeRequest):
    """Call LLM to analyze stock data. Returns strict JSON."""
    stock = req.stock_data
    ticker = req.ticker

    # Build a clean summary of stock data for the LLM
    data_summary = {
        "ticker": ticker,
        "name": stock.get("name", ticker),
        "price": stock.get("price"),
        "change": stock.get("change"),
        "change_percent": stock.get("change_percent"),
        "volume": stock.get("volume"),
        "day_high": stock.get("day_high"),
        "day_low": stock.get("day_low"),
        "fifty_two_week_high": stock.get("fifty_two_week_high"),
        "fifty_two_week_low": stock.get("fifty_two_week_low"),
        "market_cap": stock.get("market_cap"),
        "pe_ratio": stock.get("pe_ratio"),
        "recent_trend": [
            {"date": d["date"], "close": d["close"]}
            for d in stock.get("chart_data", [])[-5:]
        ],
    }

    system_prompt = """你是一个专业的股票数据分析师。你必须严格只输出JSON格式，不得添加任何其他文字、解释或问候语。不要使用markdown代码块。只输出纯JSON。"""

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

重要提醒: 只输出JSON对象，以{{开始，以}}结束。不要包含```json```标记。不要添加任何其他文字。"""

    try:
        response = anthropic_client.messages.create(
            model=LLM_MODEL,
            max_tokens=500,
            temperature=0.3,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_prompt},
            ],
        )

        # Extract text, skipping thinking blocks (DeepSeek may include them)
        text_blocks = [b for b in response.content if b.type == "text"]
        if not text_blocks:
            raise ValueError("No text in LLM response — only thinking blocks returned")
        llm_output = text_blocks[0].text.strip()
        logger.info(f"LLM raw output: {llm_output[:300]}")

        parsed = parse_llm_json(llm_output)

        # Validate required fields
        required = ["summary", "sentiment", "risk_level", "key_points"]
        for field in required:
            if field not in parsed:
                raise ValueError(f"Missing required field in LLM response: {field}")

        valid_sentiments = {"Bullish", "Neutral", "Bearish"}
        valid_risks = {"Low", "Medium", "High"}

        if parsed["sentiment"] not in valid_sentiments:
            parsed["sentiment"] = "Neutral"
        if parsed["risk_level"] not in valid_risks:
            parsed["risk_level"] = "Medium"

        return {
            "success": True,
            "analysis": parsed,
            "raw": llm_output,
        }

    except ValueError as e:
        logger.error(f"JSON parse error: {e}")
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error(f"LLM API error: {e}")
        raise HTTPException(status_code=500, detail=f"LLM API error: {str(e)}")


@app.post("/api/history")
async def save_history(req: HistorySaveRequest):
    """Save analysis to Supabase."""
    if not supabase:
        return {"success": False, "data": None, "detail": "Supabase not configured"}

    try:
        result = (
            supabase.table("stock_analyses")
            .insert({
                "ticker": req.ticker.upper(),
                "stock_data": json.dumps(req.stock_data),
                "ai_summary": req.ai_summary,
                "sentiment": req.sentiment,
                "risk_level": req.risk_level,
                "key_points": json.dumps(req.key_points),
                "raw_response": json.dumps(req.raw_response),
            })
            .execute()
        )
        return {"success": True, "data": result.data}
    except Exception as e:
        logger.error(f"Supabase insert error: {e}")
        return {"success": False, "data": None, "detail": str(e)}


@app.get("/api/history")
async def get_history():
    """Get analysis history from Supabase."""
    if not supabase:
        return {"success": True, "data": []}

    try:
        result = (
            supabase.table("stock_analyses")
            .select("*")
            .order("created_at", desc=True)
            .limit(20)
            .execute()
        )
        return {"success": True, "data": result.data}
    except Exception as e:
        logger.error(f"Supabase query error: {e}")
        return {"success": True, "data": []}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
