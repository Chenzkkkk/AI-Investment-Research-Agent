import React, { useEffect, useRef, useState } from 'react'
import { X, ExternalLink, LoaderCircle, ArrowUpRight } from 'lucide-react'
import { post, formatTime, displayNumber, pct } from './shared'

function money(value) {
  if (value == null) return '—'
  if (value !== 0 && Math.abs(value) < 1e6) return displayNumber(value / 1e4, 1) + ' 万元'
  return displayNumber(value / 1e8)
}

function Statements({ financials }) {
  if (!financials) return <p className="muted">未取得可比财报，暂不展示财务数字。</p>
  const { period, prior_period, published_at, rows, source } = financials
  return (
    <div className="statement">
      <h3>
        同期财报对照 <small>单位为亿元，另标除外</small>
      </h3>
      <div className="statement-grid" tabIndex={0} role="region" aria-label="可横向滚动查看财务指标">
        <table>
          <thead>
            <tr>
              <th>财务指标</th>
              <th>{period}</th>
              <th>{prior_period}</th>
              <th>同比</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.key}>
                <th scope="row">
                  {row.label}
                  {row.conflict && <small> · 冲突</small>}
                </th>
                <td>{money(row.current)}</td>
                <td>{money(row.prior)}</td>
                <td>{pct(row.yoy_pct)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small muted">
        {source} · 披露日 {published_at}。缺数、冲突或上年基数非正时不算同比。
      </p>
    </div>
  )
}

export default function CompanyFacts({ code, close, research }) {
  const [data, setData] = useState(null),
    [error, setError] = useState(''),
    [attempt, retry] = useState(0)
  const panel = useRef(null)
  useEffect(() => {
    const controller = new AbortController()
    setError('')
    post('/market/' + code + '/company', undefined, controller.signal)
      .then((d) => {
        if (d.symbol !== code) throw new Error('标的不一致，请重新获取。')
        setData(d)
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(e.message)
      })
    return () => controller.abort()
  }, [code, attempt])
  useEffect(() => {
    if (data || error) panel.current?.scrollIntoView({ block: 'nearest' })
  }, [data, error])
  const follow = () => {
    const prompt = [
      '请复核 ' + data.name + '（' + code + '）的经营质量与最新公告。',
      data.financials
        ? '先核对 ' + data.financials.period + ' 的累计数据和上年同期，查是否有更新或更正。'
        : '请先补查最新实际披露的报告。',
      '把利润、经营现金流、应收账款和存货相互对照。检验现金回笼是否支持增长，并写明支持证据、反证、缺失资料和下期核验指标。',
      ...data.announcements.slice(0, 3).map((a) => a.published_at + ' ' + a.title + ' ' + a.url),
    ]
    research(prompt.join('\n'), 'ashare')
  }
  return (
    <section id="company-facts" className="panel company-facts" ref={panel} aria-live="polite">
      <div className="panel-title">
        <h2>{data?.name || code} · 财报与公告</h2>
        <button className="icon-button" aria-label="收起财报与公告" onClick={close}>
          <X size={17} />
        </button>
      </div>
      {error ? (
        <p role="alert" className="warning">
          {error}{' '}
          <button className="text-link" onClick={() => retry((n) => n + 1)}>
            重试
          </button>
        </p>
      ) : !data ? (
        <p className="small muted">
          <LoaderCircle className="spin" size={15} /> 正在读取公开财报和巨潮资讯公告，不调用模型…
        </p>
      ) : (
        <>
          <div className="facts-meta">
            <span>
              {code} ·{' '}
              {data.fallback
                ? '更新失败，沿用快照'
                : data.cached
                  ? '本地快照'
                  : data.statement_cache
                    ? '部分财报来自缓存'
                    : '公开查询'}{' '}
              · {formatTime(data.checked_at)}
            </span>
            <button className="text-link" onClick={follow}>
              带入研究草稿 <ArrowUpRight size={15} />
            </button>
          </div>
          {data.warnings.map((w) => (
            <p key={w} className="warning">
              {w}
            </p>
          ))}
          <div className="facts-grid">
            <Statements financials={data.financials} />
            <section className="filings">
              <h3>
                近期公告 <small>巨潮资讯网 · 原文</small>
              </h3>
              {data.announcements.map((a) => (
                <a key={a.url} target="_blank" rel="noreferrer" href={a.url} title={a.title}>
                  <time>{a.published_at.slice(5)}</time>
                  <span>{a.title.replace(/^.*?[:：]/, '')}</span>
                  <ExternalLink size={13} />
                </a>
              ))}
              {!data.announcements.length && <div className="quiet-empty">未取得原文入口</div>}
            </section>
          </div>
          <p className="small muted">{data.limits}</p>
        </>
      )}
    </section>
  )
}
