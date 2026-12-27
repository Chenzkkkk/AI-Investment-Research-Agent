import React, { useState } from 'react'
import { day } from './shared'
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
  Legend,
} from 'recharts'
export default function ChartPanel({ charts }) {
  const [chosen, setChosen] = useState(0)
  const candle = charts.candles[chosen]
  return (
    <div className="charts-panel">
      {charts.warnings.map((w, i) => (
        <div className="notice" key={i}>
          {w}
        </div>
      ))}
      {charts.candles.length > 0 ? (
        <section>
          <div className="section-line">
            <h2>价格与时间</h2>
            <select aria-label="选择股票" value={chosen} onChange={(e) => setChosen(Number(e.target.value))}>
              {charts.candles.map((c, i) => (
                <option key={i} value={i}>
                  {c.label}
                </option>
              ))}
            </select>
          </div>
          <p className="muted small">收盘价 · 元 / 历史日线快照</p>
          <div className="chart-area">
            <ResponsiveContainer width="100%" height={320}>
              <LineChart data={candle.rows}>
                <CartesianGrid vertical={false} stroke="var(--line)" />
                <XAxis
                  dataKey="date"
                  tick={{ fill: 'var(--muted)', fontSize: 11 }}
                  minTickGap={55}
                  tickFormatter={(v) => String(v).slice(5, 10)}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  domain={['auto', 'auto']}
                  tick={{ fill: 'var(--muted)', fontSize: 11 }}
                  width={50}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  contentStyle={{
                    background: 'var(--surface)',
                    border: '1px solid var(--line)',
                    borderRadius: 4,
                  }}
                />
                <Line
                  type="linear"
                  name="收盘价 / 元"
                  dataKey="close"
                  stroke="var(--accent)"
                  strokeWidth={2}
                  dot={false}
                  connectNulls={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <p className="small muted">
            来源：{candle.meta.source} · {candle.meta.adjustment} · 截止 {candle.meta.end}
            。仅展示保存的观测值，不补值。
          </p>
          <div className="data-table-wrap">
            <table>
              <thead>
                <tr>
                  {['日期', '开盘 / 元', '最高 / 元', '最低 / 元', '收盘 / 元', '成交量 / 股'].map((x) => (
                    <th key={x}>{x}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {candle.rows
                  .slice(-8)
                  .reverse()
                  .map((r, i) => (
                    <tr key={i}>
                      <td>{day(r.date)}</td>
                      {['open', 'high', 'low', 'close', 'volume'].map((k) => (
                        <td key={k}>
                          {r[k] == null
                            ? '—'
                            : Number(r[k]).toLocaleString('zh-CN', { maximumFractionDigits: 2 })}
                        </td>
                      ))}
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : (
        <div className="empty-state">本次研究没有保存可重绘的日线快照；研究正文与已取得材料仍可阅读。</div>
      )}
      {charts.finances.map((f, i) => (
        <section className="finance-chart" key={i}>
          <h2>{f.label} · 财务透视</h2>
          <p className="small muted">金额单位：亿元。只比较完整年度，缺失值保留为空。</p>
          <ResponsiveContainer width="100%" height={290}>
            <BarChart
              data={f.rows
                .filter((r) => String(r['报告期']).endsWith('12-31'))
                .map((r) => ({
                  ...r,
                  收入: r['收入'] == null ? null : r['收入'] / 1e8,
                  经营现金流: r['经营现金流'] == null ? null : r['经营现金流'] / 1e8,
                  归母净利润: r['归母净利润'] == null ? null : r['归母净利润'] / 1e8,
                }))}
            >
              <CartesianGrid vertical={false} stroke="var(--line)" />
              <XAxis dataKey="报告期" tick={{ fill: 'var(--muted)', fontSize: 11 }} />
              <YAxis tick={{ fill: 'var(--muted)', fontSize: 11 }} />
              <Tooltip contentStyle={{ background: 'var(--surface)', border: '1px solid var(--line)' }} />
              <Legend />
              <Bar dataKey="收入" fill="var(--chart-primary)" />
              <Bar dataKey="经营现金流" fill="var(--chart-secondary)" />
              <Bar dataKey="归母净利润" fill="var(--chart-tertiary)" />
            </BarChart>
          </ResponsiveContainer>
        </section>
      ))}
    </div>
  )
}
