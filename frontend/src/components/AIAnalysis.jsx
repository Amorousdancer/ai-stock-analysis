export default function AIAnalysis({ analysis, ticker, onSave }) {
  if (!analysis) return null

  const sentimentClass = analysis.sentiment?.toLowerCase() || 'neutral'
  const riskClass = `risk-${(analysis.risk_level || 'medium').toLowerCase()}`

  const sentimentLabels = {
    Bullish: '看涨',
    Neutral: '中性',
    Bearish: '看跌',
  }

  const riskLabels = {
    Low: '低风险',
    Medium: '中风险',
    High: '高风险',
  }

  return (
    <div className="analysis-card">
      <div className="analysis-header">
        <h3>AI 分析结果 — {ticker}</h3>
        <div className="badges">
          <span className={`badge ${sentimentClass}`}>
            {sentimentLabels[analysis.sentiment] || analysis.sentiment}
          </span>
          <span className={`badge ${riskClass}`}>
            {riskLabels[analysis.risk_level] || analysis.risk_level}
          </span>
        </div>
      </div>

      <div className="analysis-summary">
        <p>{analysis.summary}</p>
      </div>

      {analysis.key_points && analysis.key_points.length > 0 && (
        <div className="key-points">
          <h4>技术要点</h4>
          <ul>
            {analysis.key_points.map((point, i) => (
              <li key={i}>{point}</li>
            ))}
          </ul>
        </div>
      )}

      <button className="save-btn" onClick={onSave}>
        保存到历史记录
      </button>
    </div>
  )
}
