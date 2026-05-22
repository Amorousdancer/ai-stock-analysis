import { useState } from 'react'

export default function StockInput({ onSearch, loading }) {
  const [ticker, setTicker] = useState('')

  const handleSubmit = (e) => {
    e.preventDefault()
    if (ticker.trim()) {
      onSearch(ticker.trim())
    }
  }

  return (
    <form className="input-section" onSubmit={handleSubmit}>
      <input
        type="text"
        value={ticker}
        onChange={(e) => setTicker(e.target.value)}
        placeholder="输入股票代码 (如 AAPL)"
        maxLength={10}
        disabled={loading}
      />
      <button className="search-btn" type="submit" disabled={loading || !ticker.trim()}>
        搜索
      </button>
    </form>
  )
}
