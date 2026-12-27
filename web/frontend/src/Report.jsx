import React, { useEffect, useState, lazy, Suspense } from 'react'
import {
  ArrowUpRight,
  ArrowLeft,
  Check,
  FileText,
  ExternalLink,
  Download,
  LoaderCircle,
  Star,
  AlertTriangle,
  CircleDashed,
  RotateCw,
} from 'lucide-react'
import { api, day, labelModel } from './shared'

import Markdown from './Markdown'
const ChartPanel = lazy(() => import('./ChartPanel'))
export default function Report({ route, back, favorites, onFavorites, research }) {
  const [result, setResult] = useState(null),
    [error, setError] = useState(''),
    [tab, setTab] = useState('report'),
    [charts, setCharts] = useState(null)
  const base = `/report/${route.kind}/${route.id}`
  useEffect(() => {
    const controller = new AbortController()
    setResult(null)
    setCharts(null)
    setTab('report')
    setError('')
    api(base, { signal: controller.signal })
      .then(setResult)
      .catch((e) => {
        if (e.name !== 'AbortError') setError(e.message)
      })
    return () => controller.abort()
  }, [base])
  useEffect(() => {
    if (tab !== 'charts' || charts) return
    const c = new AbortController()
    api(base + '/charts', { signal: c.signal })
      .then(setCharts)
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message)
      })
    return () => c.abort()
  }, [tab, base, charts])
  if (error)
    return (
      <div className="workspace-page">
        <button className="text-link" onClick={back}>
          <ArrowLeft size={16} /> 返回研究档案
        </button>
        <div className="notice error" role="alert">
          {error}
        </div>
      </div>
    )
  if (!result)
    return (
      <div className="loading-state">
        <LoaderCircle className="spin" />
        <p>正在打开研究档案</p>
      </div>
    )
  const evidence = result.evidence || {}
  const followUp = () => {
    const unknown = (result.coverage?.items || [])
      .filter((x) => ['missing', 'conflict', 'not_run'].includes(x.status))
      .slice(0, 4)
      .map((x) => x.label || x.factor)
    const prompt = [
      '重新核查这份 ' + day(result.date) + ' 的历史研究《' + result.title + '》。',
      unknown.length ? '优先补查 ' + unknown.join('、') + '。' : '',
      '请按最新可核验的披露、行情和原文重新取证，列出变化、反证和仍无法回答的问题。历史档案不作为新数据。',
      ...result.sources.slice(0, 4).map((s) => s.url),
    ]
      .filter(Boolean)
      .join('\n')
    research(prompt, result.kind === 'example' && result.id === 'intelligence' ? 'intelligence' : 'auto')
  }
  const saveMarkdown = () => {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([result.report], { type: 'text/markdown;charset=utf-8' }))
    a.download = result.title + '.md'
    a.click()
    URL.revokeObjectURL(a.href)
  }
  return (
    <div data-ui className="workspace-page report-page">
      <button className="text-link" onClick={back}>
        <ArrowLeft size={16} /> 返回研究档案
      </button>
      <div className="report-cover">
        <h1>{result.title}</h1>
        <div className="report-cover-meta">
          <span>{day(result.date)}</span>
          <span>{result.evidence_count} 条工具记录</span>
          <span>{result.sources.length} 个原文入口</span>
          {result.model && <span>{labelModel(result.model)}</span>}
          {result.usage?.model_calls > 0 && <span>模型调用 {result.usage.model_calls} 次</span>}
          {evidence.market_dates?.length > 0 && <span>行情至 {evidence.market_dates.at(-1)}</span>}
          {evidence.periods?.length > 0 && <span>财报期至 {evidence.periods[0]}</span>}
        </div>
        {evidence.warnings?.map((w) => (
          <div className="reader-alert" key={w}>
            <AlertTriangle size={14} />
            {w}
          </div>
        ))}
        {evidence.failed > 0 && (
          <button className="reader-alert" onClick={() => setTab('coverage')}>
            <AlertTriangle size={14} />
            {evidence.failed} 次工具调用未能取得资料，查看记录 <ArrowUpRight size={13} />
          </button>
        )}
        {result.status === 'partial' && (
          <div className="notice">这份历史研究尚未完成全部阶段；请结合保留的证据与缺口阅读。</div>
        )}
        <div className="report-export">
          <button className="button" onClick={followUp}>
            <RotateCw size={14} />
            发起复查
          </button>
          {route.kind !== 'example' && (
            <a
              className="button secondary"
              href={'http://127.0.0.1:8502/?' + route.kind + '=' + route.id}
              target="_blank"
              rel="noreferrer"
            >
              完整交互图表 <ExternalLink size={15} />
            </a>
          )}
          {route.kind !== 'example' && (
            <button
              className="button secondary"
              onClick={() =>
                api('/favorite/' + route.kind + '/' + route.id, { method: 'POST' })
                  .then((x) => onFavorites(x.favorites))
                  .catch((e) => setError(e.message))
              }
            >
              <Star
                size={15}
                fill={favorites.includes(route.kind + ':' + route.id) ? 'currentColor' : 'none'}
              />
              {favorites.includes(route.kind + ':' + route.id) ? '已收藏' : '收藏报告'}
            </button>
          )}
          <a className="button secondary" href={'/api' + base + '/pdf'}>
            <Download size={15} /> 导出 PDF
          </a>
          <button className="button secondary" onClick={saveMarkdown}>
            <FileText size={15} /> 保存 Markdown
          </button>
        </div>
      </div>
      <div className="research-tabs report-tabs" role="tablist" aria-label="报告内容">
        {[
          ['report', '研究正文'],
          ['charts', '数据看板'],
          ['sources', '原文与依据'],
          ['coverage', '研究覆盖'],
        ].map(([key, label]) => (
          <button role="tab" aria-selected={tab === key} key={key} onClick={() => setTab(key)}>
            {label}
          </button>
        ))}
      </div>
      {tab === 'report' && (
        <article className="report-body">
          <Markdown>{result.report}</Markdown>
        </article>
      )}
      {tab === 'sources' && (
        <div className="source-list">
          {result.sources.map((s, i) => (
            <a key={i} href={s.url} target="_blank" rel="noreferrer">
              <span>
                <FileText size={16} />
              </span>
              <div>
                <h3>{s.title}</h3>
                <p>{s.url}</p>
              </div>
              <ArrowUpRight size={19} />
            </a>
          ))}
          {!result.sources.length && (
            <div className="empty-state">这份研究未单独保存可访问的原文网址，请核对正文中的引用。</div>
          )}
        </div>
      )}
      {tab === 'coverage' && (
        <div className="coverage-list">
          {(result.coverage.items || []).map((item, i) => (
            <div key={i}>
              {item.status === 'checked' ? (
                <Check size={17} />
              ) : ['missing', 'conflict'].includes(item.status) ? (
                <AlertTriangle className="loss" size={17} />
              ) : (
                <CircleDashed size={17} />
              )}
              <div>
                <h3>{item.label || item.factor}</h3>
                <p>
                  {{
                    checked: '已核查',
                    retrieved: '已取得材料，待核查',
                    calculated: '已计算，待复核假设',
                    missing: '数据不足',
                    not_run: '尚未执行',
                    conflict: '存在矛盾',
                    not_applicable: '不适用',
                  }[item.status] || item.status}
                </p>
                {item.watch_next && <small>{item.watch_next}</small>}
              </div>
            </div>
          ))}
          {evidence.timeline?.length > 0 && (
            <section className="review-steps">
              <h2>执行与取数记录</h2>
              <p>执行成功仅说明工具返回了结果，仍需核对原文和数据口径。</p>
              {evidence.timeline.map((step, i) => (
                <div className="review-item" key={i}>
                  <span>{step.id}</span>
                  <div>
                    {step.stage}
                    {step.subject && ' · ' + step.subject}
                    <small>
                      {[step.date, step.cached ? '使用缓存' : '', step.error].filter(Boolean).join(' · ')}
                    </small>
                  </div>
                  <span className={step.error ? 'warning' : ''}>{step.state}</span>
                </div>
              ))}
            </section>
          )}
          {!result.coverage.items?.length && !evidence.timeline?.length && (
            <div className="empty-state">这份历史报告未保存结构化覆盖清单。完整判断与缺项以正文为准。</div>
          )}
        </div>
      )}
      {tab === 'charts' &&
        (!charts ? (
          <div className="loading-state">
            <LoaderCircle className="spin" />
          </div>
        ) : (
          <Suspense fallback={<LoaderCircle className="spin" />}>
            <ChartPanel charts={charts} />
          </Suspense>
        ))}
    </div>
  )
}
