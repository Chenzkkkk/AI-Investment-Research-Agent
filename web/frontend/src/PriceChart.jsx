import React, { useState, useRef, useLayoutEffect } from 'react'
import { ChartCandlestick, ChartNoAxesCombined } from 'lucide-react'
import { displayNumber as num, pct, trend } from './shared'

function Plot({ rows, line }) {
  const container = useRef(null)
  const [width, setWidth] = useState(720)
  const [hover, setHover] = useState(null)
  useLayoutEffect(() => {
    const observer = new ResizeObserver((entries) =>
      setWidth(Math.max(240, Math.floor(entries[0].contentRect.width))),
    )
    observer.observe(container.current)
    return () => observer.disconnect()
  }, [])
  const right = width - 58,
    left = 3,
    top = 13,
    base = 179,
    vbase = 229
  const lo = Math.min(...rows.map((r) => r.low)),
    hi = Math.max(...rows.map((r) => r.high)),
    delta = hi - lo || 1
  const maxVolume = Math.max(1, ...rows.map((r) => r.volume || 0))
  const step = (right - left) / rows.length,
    bar = Math.max(1, Math.min(15, step * 0.65))
  const x = (i) => left + (i + 0.5) * step
  const y = (v) => base - ((base - top) * (v - lo + delta * 0.07)) / (delta * 1.14)
  const row = rows[hover] || rows.at(-1)
  const times = width < 500 ? 3 : 5
  const coords = rows.map((r, i) => x(i) + ',' + y(r.close)).join(' ')
  const active = (i) => setHover(Math.min(rows.length - 1, Math.max(0, i)))
  const move = (e) =>
    active(Math.floor((e.clientX - e.currentTarget.getBoundingClientRect().left - left) / step))
  return (
    <div className="plot" ref={container}>
      <div className="ohlc" aria-live="off">
        <strong>{row.date}</strong>
        {[
          ['开', 'open'],
          ['高', 'high'],
          ['低', 'low'],
          ['收', 'close'],
        ].map(([n, k]) => (
          <span key={k}>
            {n} <b>{num(row[k])}</b>
          </span>
        ))}
        <span>
          量 <b>{row.volume == null ? '—' : num(row.volume / 10000, 1) + ' 万股'}</b>
        </span>
      </div>
      <svg
        width="100%"
        height={255}
        viewBox={'0 0 ' + width + ' 255'}
        tabIndex={0}
        role="img"
        aria-label={'价格与成交量，左右方向键切换交易日。' + row.date + ' 收盘 ' + row.close + ' 元'}
        onPointerMove={move}
        onPointerDown={move}
        onPointerLeave={() => setHover(null)}
        onBlur={() => setHover(null)}
        onKeyDown={(e) => {
          if (['ArrowLeft', 'ArrowRight'].includes(e.key)) {
            e.preventDefault()
            active((hover ?? rows.length - 1) + (e.key === 'ArrowLeft' ? -1 : 1))
          }
        }}
      >
        <defs>
          <linearGradient id="priceArea" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="var(--accent)" stopOpacity=".23" />
            <stop offset="1" stopColor="var(--accent)" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[0, 1, 2, 3, 4].map((i) => {
          const yy = top + ((base - top) * i) / 4
          return (
            <g key={i}>
              <line
                x1={left}
                x2={right}
                y1={yy}
                y2={yy}
                stroke="var(--line)"
                strokeDasharray={i === 4 ? '' : '3 4'}
              />
              <text x={width - 1} y={yy + 4} textAnchor="end">
                {num(hi + delta * 0.07 - (delta * 1.14 * i) / 4)}
              </text>
            </g>
          )
        })}
        {rows.map((r, i) => {
          const leftEdge = x(i) - bar / 2
          const vol = ((r.volume || 0) * 39) / maxVolume
          return (
            <g key={r.date} className={trend(r.close - r.open)}>
              <rect x={leftEdge} width={bar} y={vbase - vol} height={vol} fill="currentColor" opacity=".48" />
              {!line && (
                <>
                  <line
                    x1={x(i)}
                    x2={x(i)}
                    y1={y(r.high)}
                    y2={y(r.low)}
                    stroke="currentColor"
                    strokeWidth="1.15"
                  />
                  <rect
                    x={leftEdge}
                    width={bar}
                    y={Math.min(y(r.open), y(r.close))}
                    height={Math.max(1.25, Math.abs(y(r.open) - y(r.close)))}
                    fill="currentColor"
                  />
                </>
              )}
            </g>
          )
        })}
        {line && (
          <>
            <polygon
              points={x(0) + ',' + base + ' ' + coords + ' ' + x(rows.length - 1) + ',' + base}
              fill="url(#priceArea)"
            />
            <polyline
              points={coords}
              fill="none"
              stroke="var(--accent)"
              strokeWidth="2.2"
              strokeLinejoin="round"
            />
          </>
        )}
        {Array.from({ length: times }, (_, k) => {
          const i = Math.round((k * (rows.length - 1)) / (times - 1))
          return (
            <text
              key={k}
              x={k === 0 ? left : k === times - 1 ? right : x(i)}
              y={249}
              textAnchor={k === 0 ? 'start' : k === times - 1 ? 'end' : 'middle'}
            >
              {rows[i].date.slice(5)}
            </text>
          )
        })}
        {hover != null && rows[hover] && (
          <g>
            <line
              x1={x(hover)}
              x2={x(hover)}
              y1={top}
              y2={vbase}
              stroke="var(--muted)"
              strokeDasharray="3 3"
            />
            <line
              x1={left}
              x2={right}
              y1={y(row.close)}
              y2={y(row.close)}
              stroke="var(--muted)"
              strokeDasharray="3 3"
            />
            <circle
              cx={x(hover)}
              cy={y(row.close)}
              r="4"
              fill="var(--accent)"
              stroke="var(--surface)"
              strokeWidth="2"
            />
          </g>
        )}
      </svg>
    </div>
  )
}
export default function PriceChart({ bars, quote, period, setPeriod }) {
  const [line, setLine] = useState(false)
  const metric = bars.metrics[String(period)]
  const mismatch =
    quote &&
    quote.data_time.slice(0, 10) === bars.as_of &&
    quote.data_time.slice(11, 16) >= '15:00' &&
    Math.abs(quote.price - bars.rows.at(-1).close) >= 0.005
  return (
    <>
      <div className="chart-toolbar">
        <div className="segmented">
          {[20, 60, 120].map((n) => (
            <button key={n} aria-pressed={period === n} onClick={() => setPeriod(n)}>
              {n} 日
            </button>
          ))}
        </div>
        <span>不复权 · 元/股</span>
        <div className="segmented">
          <button aria-label="日 K 线" aria-pressed={!line} onClick={() => setLine(false)}>
            <ChartCandlestick size={16} />
          </button>
          <button aria-label="收盘价折线" aria-pressed={line} onClick={() => setLine(true)}>
            <ChartNoAxesCombined size={16} />
          </button>
        </div>
      </div>
      <Plot rows={bars.rows.slice(-period)} key={period + bars.symbol} line={line} />
      <div className="chart-metrics">
        <div>
          <span>区间涨跌</span>
          <b className={trend(metric.change_pct)}>{pct(metric.change_pct)}</b>
        </div>
        <div>
          <span>收盘最大回撤</span>
          <b>{pct(metric.drawdown_pct)}</b>
        </div>
        <div>
          <span>区间最高</span>
          <b>{num(metric.high)}</b>
        </div>
        <div>
          <span>区间最低</span>
          <b>{num(metric.low)}</b>
        </div>
      </div>
      <div className="chart-source">
        {bars.fallback ? '更新失败 · 沿用本地快照 · ' : bars.cached ? '缓存 · ' : ''}
        {bars.source} · {metric.first} 至 {metric.last} · {metric.count} 条日线
      </div>
      {mismatch && <p className="warning">报价与同日日线收盘不一致，请核对来源后再使用。</p>}
      {quote && quote.data_time.slice(0, 10) < bars.as_of && (
        <p className="warning">报价早于最近日线，刷新前请勿将其用作现价。</p>
      )}
      {quote && quote.data_time.slice(0, 10) > bars.as_of && (
        <p className="warning">最新报价晚于日线截止日，区间指标未包含该报价。</p>
      )}
    </>
  )
}
