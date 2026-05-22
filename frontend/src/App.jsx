import { useState } from 'react'
import StockInput from './components/StockInput'
import StockOverview from './components/StockOverview'
import StockChart from './components/StockChart'
import AIAnalysis from './components/AIAnalysis'
import HistoryList from './components/HistoryList'

const API_BASE = '/api'

export default function App() {
  const [stockData, setStockData] = useState(null)
  const [analysis, setAnalysis] = useState(null)
  const [loading, setLoading] = useState(false)
  const [analyzing, setAnalyzing] = useState(false)
  const [error, setError] = useState('')
  const [historyRefresh, setHistoryRefresh] = useState(0)

  const fetchStock = async (ticker) => {
    setLoading(true)
    setError('')
    setAnalysis(null)
    setStockData(null)
    try {
      const res = await fetch(`${API_BASE}/stock/${ticker.toUpperCase()}`)
      if (!res.ok) {
        const err = await res.json()
        throw new Error(err.detail || 'Failed to fetch stock data')
      }
      const data = await res.json()
      setStockData(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const analyzeStock = async () => {
    if (!stockData) return
    setAnalyzing(true)
    setError('')
    try {
      const res = await fetch(`${API_BASE}/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ticker: stockData.ticker,
          stock_data: stockData,
        }),
      })
      if (!res.ok) {
        const err = await res.json()
        throw new Error(err.detail || 'AI analysis failed')
      }
      const data = await res.json()
      setAnalysis(data.analysis)
    } catch (e) {
      setError(e.message)
    } finally {
      setAnalyzing(false)
    }
  }

  const saveToHistory = async () => {
    if (!stockData || !analysis) return
    try {
      const res = await fetch(`${API_BASE}/history`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ticker: stockData.ticker,
          stock_data: stockData,
          ai_summary: analysis.summary,
          sentiment: analysis.sentiment,
          risk_level: analysis.risk_level,
          key_points: analysis.key_points,
          raw_response: analysis,
        }),
      })
      if (res.ok) {
        setHistoryRefresh((n) => n + 1)
      }
    } catch (e) {
      console.error('Save failed:', e)
    }
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>AI 股票分析面板</h1>
        <p className="subtitle">输入股票代码，获取实时行情与 AI 智能分析</p>
      </header>

      <StockInput onSearch={fetchStock} loading={loading} />

      {error && <div className="error-banner">{error}</div>}

      {loading && (
        <div className="loading-container">
          <div className="spinner" />
          <p>正在获取股票数据...</p>
        </div>
      )}

      {stockData && (
        <>
          <div className="dashboard-grid">
            <StockOverview data={stockData} />
            <StockChart data={stockData.chart_data} ticker={stockData.ticker} />
          </div>

          <div className="analyze-section">
            <button
              className="analyze-btn"
              onClick={analyzeStock}
              disabled={analyzing}
            >
              {analyzing ? (
                <>
                  <span className="spinner-small" />
                  AI 分析中...
                </>
              ) : (
                'AI 分析'
              )}
            </button>
          </div>

          {analysis && (
            <AIAnalysis
              analysis={analysis}
              ticker={stockData.ticker}
              onSave={saveToHistory}
            />
          )}
        </>
      )}

      <HistoryList refresh={historyRefresh} apiBase={API_BASE} />
    </div>
  )
}
