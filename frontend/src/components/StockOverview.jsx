const formatter = new Intl.NumberFormat('en-US')
const usdFormatter = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: 2 })

function formatMarketCap(cap) {
  if (!cap || cap === 0) return 'N/A'
  if (cap >= 1e12) return `$${(cap / 1e12).toFixed(2)}T`
  if (cap >= 1e9) return `$${(cap / 1e9).toFixed(2)}B`
  if (cap >= 1e6) return `$${(cap / 1e6).toFixed(2)}M`
  return `$${formatter.format(cap)}`
}

export default function StockOverview({ data }) {
  const changeClass = data.change >= 0 ? 'positive' : 'negative'
  const changeSign = data.change >= 0 ? '+' : ''

  return (
    <div className="overview-card">
      <h3>行情概览</h3>
      <div className="ticker-name">{data.ticker}</div>
      <div className="company-name">{data.name}</div>
      <div className="price-row">
        <span className="price">{usdFormatter.format(data.price)}</span>
        <span className={`change ${changeClass}`}>
          {changeSign}{data.change.toFixed(2)} ({changeSign}{data.change_percent.toFixed(2)}%)
        </span>
      </div>
      <div className="metrics-grid">
        <div className="metric">
          <span className="metric-label">成交量</span>
          <span className="metric-value">{formatter.format(data.volume)}</span>
        </div>
        <div className="metric">
          <span className="metric-label">市值</span>
          <span className="metric-value">{formatMarketCap(data.market_cap)}</span>
        </div>
        <div className="metric">
          <span className="metric-label">日内最高</span>
          <span className="metric-value">${data.day_high?.toFixed(2) || 'N/A'}</span>
        </div>
        <div className="metric">
          <span className="metric-label">日内最低</span>
          <span className="metric-value">${data.day_low?.toFixed(2) || 'N/A'}</span>
        </div>
        <div className="metric">
          <span className="metric-label">52周最高</span>
          <span className="metric-value">${data.fifty_two_week_high?.toFixed(2) || 'N/A'}</span>
        </div>
        <div className="metric">
          <span className="metric-label">52周最低</span>
          <span className="metric-value">${data.fifty_two_week_low?.toFixed(2) || 'N/A'}</span>
        </div>
      </div>
    </div>
  )
}
