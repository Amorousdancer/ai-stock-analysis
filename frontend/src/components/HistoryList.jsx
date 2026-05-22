import { useState, useEffect } from 'react'

export default function HistoryList({ refresh, apiBase }) {
  const [records, setRecords] = useState([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function fetchHistory() {
      setLoading(true)
      try {
        const res = await fetch(`${apiBase}/history`)
        if (res.ok) {
          const data = await res.json()
          if (!cancelled && data.success) {
            setRecords(data.data || [])
          }
        }
      } catch (e) {
        console.error('History load failed:', e)
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    fetchHistory()
    return () => { cancelled = true }
  }, [refresh, apiBase])

  const sentimentLabels = {
    Bullish: '看涨',
    Neutral: '中性',
    Bearish: '看跌',
  }

  return (
    <div className="history-section">
      <h3>历史分析记录</h3>
      {loading && <p style={{ color: '#8b949e', textAlign: 'center', padding: '12px' }}>加载中...</p>}
      {!loading && records.length === 0 && (
        <div className="empty-history">暂无历史记录，完成一次AI分析后点击保存即可</div>
      )}
      <div className="history-list">
        {records.map((r) => (
          <div className="history-item" key={r.id}>
            <div className="history-left">
              <span className="history-ticker">{r.ticker}</span>
              <span className="history-summary">{r.ai_summary}</span>
            </div>
            <div className="history-right">
              <span className={`badge ${r.sentiment?.toLowerCase() || 'neutral'}`}>
                {sentimentLabels[r.sentiment] || r.sentiment}
              </span>
              <span className="history-date">
                {new Date(r.created_at).toLocaleDateString('zh-CN')}
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
