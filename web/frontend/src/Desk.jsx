import React, { useState, useEffect, useRef } from 'react'
import {
  ArrowUpRight,
  ArrowRight,
  ArrowUp,
  ArrowDown,
  RefreshCw,
  Plus,
  Star,
  Search,
  NotebookPen,
  ClipboardCopy,
  Check,
  ChevronRight,
  FileText,
  LoaderCircle,
  Activity,
  CalendarDays,
  Files,
} from 'lucide-react'
import {
  api,
  post,
  displayNumber as num,
  pct,
  trend,
  formatTime,
  taskActive,
  labelModel,
  day,
  categoryName,
} from './shared'
import { chosenModel } from './Settings'
import PriceChart from './PriceChart'
import CompanyFacts from './CompanyFacts'
import { Journal, NoteEditor } from './Journal'

function QuoteBoard({ market, desk, refresh, working }) {
  const quotes = market.quotes || {}
  const stamps = [
    ...new Set(
      Object.keys(desk.indices)
        .map((k) => quotes[k]?.data_time?.slice(0, 10))
        .filter(Boolean),
    ),
  ]
  return (
    <section className="indices panel" aria-label="市场概览">
      <div className="index-intro">
        <div>
          <Activity size={16} />
          市场概览
        </div>
        <small>
          {stamps.length === 1
            ? stamps[0] + ' 快照'
            : stamps.length
              ? '各指数日期不一致'
              : working
                ? '读取中'
                : '未取得报价'}
        </small>
      </div>
      {Object.entries(desk.indices).map(([code, name]) => {
        const q = quotes[code],
          change = q?.change_pct
        return (
          <a
            key={code}
            className="index-item"
            href={q?.url}
            target="_blank"
            rel="noreferrer"
            title={
              q ? '腾讯证券 · ' + formatTime(q.data_time) + (q.fallback ? ' · 缓存' : '') : '暂无有效报价'
            }
          >
            <span>
              {name}
              {q?.fallback && ' · 缓存'}
              {stamps.length > 1 && q && ' · ' + q.data_time.slice(5, 10)}
            </span>
            <div>
              <b>{num(q?.price)}</b>
              <span className={trend(change)}>
                {change > 0 ? <ArrowUp /> : change < 0 ? <ArrowDown /> : null}
                {pct(change)}
              </span>
            </div>
          </a>
        )
      })}
      <button
        className="icon-button"
        aria-label="刷新行情"
        title="刷新行情和日线"
        onClick={refresh}
        disabled={working}
      >
        <RefreshCw size={16} className={working ? 'spin' : ''} />
      </button>
    </section>
  )
}

function Handoff({ name, quote, bars, period }) {
  const [state, setState] = useState('')
  const copy = async () => {
    const m = bars?.metrics[period]
    const lines = ['请和我一起复核 ' + name + '，补查新公告和反证，区分事实、假设与未知。']
    if (quote)
      lines.push(
        '腾讯证券报价 ' +
          quote.price +
          ' 元/股，行情时间 ' +
          quote.data_time +
          '，' +
          quote.freshness +
          (quote.fallback ? '（缓存）' : '') +
          '。',
        quote.url,
      )
    if (m)
      lines.push(
        (bars.fallback ? '缓存 · ' : '') +
          bars.source +
          '，' +
          bars.basis +
          '，' +
          m.first +
          ' 到 ' +
          m.last +
          '，共 ' +
          m.count +
          ' 条。区间涨跌 ' +
          pct(m.change_pct) +
          '，收盘最大回撤 ' +
          pct(m.drawdown_pct) +
          '。',
      )
    if (m && quote && quote.data_time.slice(0, 10) !== m.last)
      lines.push('报价与日线日期不同，区间数据仅采用日线。')
    if (
      m &&
      quote &&
      quote.data_time.slice(0, 10) === m.last &&
      quote.data_time.slice(11, 16) >= '15:00' &&
      Math.abs(quote.price - bars.rows.at(-1).close) >= 0.005
    )
      lines.push('同日收盘价与报价有冲突，先核对来源。')
    lines.push('以上为知衡本地快照，非实时委托依据。请先核对日期与口径。')
    try {
      await navigator.clipboard.writeText(lines.join('\n'))
      setState('已复制')
    } catch {
      setState('剪贴板不可用')
    }
    setTimeout(() => setState(''), 2400)
  }
  return (
    <button className="text-link" title="只复制本页公开行情和来源，不含笔记、账户或密钥" onClick={copy}>
      {state === '已复制' ? <Check size={15} /> : <ClipboardCopy size={15} />} {state || '复制给 Codex'}
    </button>
  )
}

export default function Desk({ data, research, report, go, preferences, settingsOpen }) {
  const [period, setPeriod] = useState(60),
    [facts, setFacts] = useState(null)
  const [autoRefresh, setAutoRefresh] = useState(false)
  const [pulse, setPulse] = useState(0)
  const [clock, setClock] = useState(Date.now)
  const [desk, setDesk] = useState(null),
    [market, setMarket] = useState({ quotes: {} })
  const [selected, setSelected] = useState(''),
    [samples, setSamples] = useState(false)
  const [bars, setBars] = useState(null),
    [quoteBusy, setQuoteBusy] = useState(false),
    [barBusy, setBarBusy] = useState(true)
  const [error, setError] = useState(''),
    [barError, setBarError] = useState(''),
    [editor, setEditor] = useState(null)
  const [draft, setDraft] = useState(''),
    [code, setCode] = useState(''),
    [validation, setValidation] = useState('')
  const [epoch, setEpoch] = useState(0),
    [editing, setEditing] = useState(false)
  const lastRefresh = useRef(0),
    lastBarRefresh = useRef(0)
  const model = chosenModel(data, preferences)
  async function reload() {
    try {
      const d = await api('/desk')
      setDesk(d)
      if (!selected) {
        setSelected(d.watchlist[0] || Object.keys(d.samples)[0])
        setSamples(!d.watchlist.length)
      }
      setError('')
    } catch (e) {
      setError(e.message)
    }
  }
  useEffect(() => {
    reload()
  }, [])
  // A page-scoped, opt-in refresh. Never fetch in hidden tabs or start research.
  useEffect(() => {
    let last = Date.now()
    const tick = () => {
      if (document.hidden) return
      const current = Date.now()
      setClock(current)
      if (autoRefresh && current - last >= 59000) {
        last = current
        setPulse((n) => n + 1)
      }
    }
    const timer = setInterval(tick, 60000)
    document.addEventListener('visibilitychange', tick)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', tick)
    }
  }, [autoRefresh])
  const codes = desk
    ? [
        ...new Set(
          [...desk.watchlist, ...(samples ? Object.keys(desk.samples) : []), selected].filter(Boolean),
        ),
      ]
    : []
  const key = codes.join(',')
  useEffect(() => {
    if (!key) return
    const ctl = new AbortController()
    setQuoteBusy(true)
    const refresh = lastRefresh.current !== epoch
    lastRefresh.current = epoch
    post('/market', { symbols: key.split(','), refresh }, ctl.signal)
      .then((d) => {
        setMarket(d)
        setError('')
      })
      .catch((e) => {
        if (!ctl.signal.aborted) setError(e.message)
      })
      .finally(() => {
        if (!ctl.signal.aborted) setQuoteBusy(false)
      })
    return () => ctl.abort()
  }, [key, epoch, pulse])
  useEffect(() => {
    if (!selected) return
    const ctl = new AbortController()
    setBarBusy(true)
    setBarError('')
    const refresh = lastBarRefresh.current !== epoch
    lastBarRefresh.current = epoch
    post('/market/' + selected + '/bars?refresh=' + refresh, undefined, ctl.signal)
      .then(setBars)
      .catch((e) => {
        if (!ctl.signal.aborted) {
          setBarError(e.message)
          setBars(null)
        }
      })
      .finally(() => {
        if (!ctl.signal.aborted) setBarBusy(false)
      })
    return () => ctl.abort()
  }, [selected, epoch])

  useEffect(() => setFacts(null), [selected])
  if (!desk)
    return (
      <div className="loading-state">
        {error ? (
          <>
            <p>{error}</p>
            <button onClick={reload}>重新加载</button>
          </>
        ) : (
          <LoaderCircle className="spin" />
        )}
      </div>
    )
  const time = new Date(clock + 8 * 3600000).toISOString()
  const today = time.slice(0, 10)
  const quotes = Object.fromEntries(
    Object.entries(market.quotes).map(([code, quote]) => {
      const old = quote.data_time.slice(0, 10) < today
      const earlier = clock - Date.parse(quote.data_time) > 900000
      return [code, { ...quote, freshness: old ? '历史快照' : earlier ? '当日较早快照' : quote.freshness }]
    }),
  )
  const q = quotes[selected],
    stock = q?.name || desk.samples[selected] || selected
  const fullName = stock === selected ? stock : stock + '（' + selected + '）'
  const daily = bars?.symbol === selected ? bars : null
  const followed = desk.watchlist.includes(selected)
  const activeTask = data.tasks.find(taskActive)
  const list = samples ? Object.keys(desk.samples) : desk.watchlist
  const choose = (c) => {
    setSelected(c)
    setValidation('')
    if (!list.includes(c)) setSamples(!desk.watchlist.includes(c) && Boolean(desk.samples[c]))
  }
  const write = (symbol, previous = null) => setEditor({ symbol, previous })
  const toggle = async (raw, remove = false) => {
    if (editing) return
    const value = raw.trim().toUpperCase()
    if (!/^\d{6}(?:\.(SH|SZ|BJ))?$/.test(value)) {
      setValidation('请输入六位 A 股代码，例如 600519')
      return
    }
    setEditing(true)
    setValidation('')
    try {
      const result = await api('/watchlist/' + value, { method: remove ? 'DELETE' : 'PUT' })
      setCode('')
      const next = await api('/desk')
      setDesk(next)
      setSamples(!next.watchlist.length)
      setSelected(remove ? next.watchlist[0] || Object.keys(next.samples)[0] : result.symbol)
    } catch (e) {
      setValidation(e.message)
    } finally {
      setEditing(false)
    }
  }
  const prompt =
    '研究' +
    fullName +
    '。请先核对报价时间、最新已披露财报和公告，再分析现金流质量、估值假设与关键风险。把事实、推断、最强反证及下一次应验证的指标分开写，注明来源和数据截止日。'
  return (
    <div className="desk">
      <section className="desk-hero">
        <div className="hero-info">
          <span>
            <CalendarDays size={14} />
            {today.replace('-', '年').replace('-', '月') + '日'}
          </span>
          <span>沪深北 A 股</span>
        </div>
        <h1>今天，想研究什么？</h1>
        <form
          className="quick-research"
          onSubmit={(e) => {
            e.preventDefault()
            if (draft.trim()) research(draft.trim(), 'auto')
          }}
        >
          <Search size={18} />
          <input
            value={draft}
            maxLength={8000}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="输入公司、股票代码或一个投资问题"
            aria-label="快速研究"
          />
          <button type="submit" disabled={!draft.trim()} aria-label="带入研究对话">
            <ArrowRight size={18} />
          </button>
        </form>
        <div className="hero-links">
          <button onClick={settingsOpen}>
            {model.configured && <span className="signal-dot" />}
            {labelModel(model.id)}
            {!model.configured && ' · 缺凭证'}
          </button>
          <i />
          {activeTask ? (
            <button onClick={() => research('', null, activeTask.id)}>
              查看进行中的研究 <ArrowUpRight size={14} />
            </button>
          ) : (
            <button onClick={() => go('reports')}>
              {data.counts.total} 份研究档案 <ArrowUpRight size={14} />
            </button>
          )}
        </div>
      </section>
      <QuoteBoard
        desk={{ ...desk, today }}
        market={{ ...market, quotes }}
        refresh={() => setEpoch((n) => n + 1)}
        working={quoteBusy || barBusy}
      />
      {error && (
        <div className="notice error" role="alert">
          {error}
        </div>
      )}
      {market.enabled === false && <div className="warning">公开行情已关闭，仅展示已有的本地快照。</div>}
      {market.enabled && Object.values(quotes).some((x) => x.fallback) && (
        <div className="warning" role="status">
          部分行情未能更新，标记“缓存”的数据来自上次查询。
        </div>
      )}
      <div className="desk-grid-main">
        <section className="panel watch">
          <div className="panel-title">
            <h2>
              <Star />
              我的自选 <small>{desk.watchlist.length}</small>
            </h2>
            <button
              className="icon-button"
              aria-label="输入股票代码"
              title="添加自选股"
              onClick={() => document.getElementById('watch-code').focus()}
            >
              <Plus size={18} />
            </button>
          </div>
          <form
            className="watch-add"
            onSubmit={(e) => {
              e.preventDefault()
              toggle(code)
            }}
          >
            <input
              id="watch-code"
              aria-label="自选股票代码"
              placeholder="六位股票代码"
              value={code}
              maxLength={9}
              onChange={(e) => {
                setCode(e.target.value)
                setValidation('')
              }}
            />
            <button disabled={editing || !code.trim()}>添加</button>
          </form>
          {validation && (
            <p className="warning" role="alert">
              {validation}
            </p>
          )}
          <div className="watch-tabs">
            <button aria-pressed={!samples} onClick={() => setSamples(false)}>
              自选
            </button>
            <button aria-pressed={samples} onClick={() => setSamples(true)}>
              示例标的
            </button>
          </div>
          <div className="watch-head">
            <span>名称 / 代码</span>
            <span>报价</span>
            <span>涨跌幅</span>
          </div>
          <div className="watch-rows">
            {list.map((c) => {
              const r = quotes[c]
              return (
                <button
                  key={c}
                  aria-pressed={c === selected}
                  onClick={() => choose(c)}
                  title={r ? formatTime(r.data_time) : '无有效报价'}
                >
                  <span>
                    <b>{r?.name || desk.samples[c] || c.slice(0, 6)}</b>
                    <small>
                      {c}
                      {r?.fallback ? ' · 缓存' : ''}
                    </small>
                  </span>
                  <b>{num(r?.price)}</b>
                  <span className={'change-tag ' + trend(r?.change_pct)}>{pct(r?.change_pct)}</span>
                </button>
              )
            })}
            {!list.length && <div className="quiet-empty">输入代码添加自选，或从示例标的开始。</div>}
          </div>
          <div className="watch-note">
            {market.enabled && (
              <label className="market-tick" title="仅当前工作台可见时刷新报价，日线与财报手动更新">
                <input
                  type="checkbox"
                  checked={autoRefresh}
                  onChange={(e) => setAutoRefresh(e.target.checked)}
                />
                每分钟刷新报价
              </label>
            )}
            {samples ? '示例供试用，不代表推荐或持仓。' : '移出自选会保留相关复盘记录。'}
            <br />
            腾讯证券 · 快照可能延迟
          </div>
        </section>
        <section className="panel security">
          <div className="security-title">
            <div>
              <h2>{stock}</h2>
              {stock !== selected && <span>{selected}</span>}
              <button
                className="icon-button follow"
                title={followed ? '移出自选' : '加入自选'}
                aria-label={followed ? '移出自选' : '加入自选'}
                aria-pressed={followed}
                disabled={editing}
                onClick={() => toggle(selected, followed)}
              >
                <Star size={18} fill={followed ? 'currentColor' : 'none'} />
              </button>
            </div>
            <button className="button" onClick={() => research(prompt)}>
              研究这只股票 <ArrowUpRight size={16} />
            </button>
          </div>
          <div className="quote-line">
            <strong>{num(q?.price)}</strong>
            <b className={trend(q?.change_pct)}>{pct(q?.change_pct)}</b>
            {q ? (
              <a
                href={q.url}
                target="_blank"
                rel="noreferrer"
                title={'本机读取时间 ' + formatTime(q.fetched_at)}
              >
                {q.fallback ? '缓存 · ' : ''}
                {q.freshness} · {formatTime(q.data_time)} 腾讯证券 <ArrowUpRight size={12} />
              </a>
            ) : (
              <span>{quoteBusy ? '正在读取行情…' : '缺少带时间戳的报价'}</span>
            )}
          </div>
          {daily ? (
            <PriceChart bars={daily} quote={q} period={period} setPeriod={setPeriod} />
          ) : (
            <div className="price-empty">
              {barBusy ? (
                <>
                  <LoaderCircle className="spin" /> 正在读取日线
                </>
              ) : (
                <>
                  <p>{barError || '没有可用日线。'}</p>
                  <button className="text-link" onClick={() => setEpoch((n) => n + 1)}>
                    重试 <RefreshCw size={15} />
                  </button>
                </>
              )}
            </div>
          )}
          <div className="security-actions">
            <button
              className="text-link"
              aria-expanded={facts === selected}
              aria-controls="company-facts"
              onClick={() => setFacts(facts === selected ? null : selected)}
            >
              <Files size={15} />
              财报与公告
            </button>
            <button className="text-link" onClick={() => write(selected)}>
              <NotebookPen size={15} />
              记录判断
            </button>
            <Handoff key={selected} name={fullName} quote={q} bars={daily} period={period} />
          </div>
        </section>
      </div>
      {facts === selected && selected && (
        <CompanyFacts key={selected} code={selected} research={research} close={() => setFacts(null)} />
      )}
      <div className="desk-grid-bottom">
        <Journal
          desk={{ ...desk, today }}
          selected={selected}
          choose={choose}
          write={write}
          research={research}
          quote={quotes}
        />
        <section className="panel recent-reports">
          <div className="panel-title">
            <h2>
              <FileText />
              最近研究
            </h2>
            <button className="text-link" onClick={() => go('reports')}>
              全部档案 <ChevronRight size={15} />
            </button>
          </div>
          {data.reports.slice(0, 4).map((r) => (
            <button key={r.kind + r.id} onClick={() => report(r)}>
              <div>
                <b>{r.title}</b>
                <small>
                  {day(r.date)} · {categoryName(r.category)} {r.status === 'partial' ? ' · 待补查' : ''}
                </small>
              </div>
              <ArrowUpRight size={16} />
            </button>
          ))}
          {!data.reports.length && (
            <div className="quiet-empty">
              完成的研究会自动归档到这里。
              {data.public_example && (
                <button onClick={() => report({ kind: 'example', id: 'technology' })}>阅读公开案例 ↗</button>
              )}
            </div>
          )}
        </section>
      </div>
      {editor && (
        <NoteEditor
          code={editor.symbol}
          desk={{ ...desk, today }}
          previous={editor.previous}
          close={() => setEditor(null)}
          onSave={reload}
        />
      )}
    </div>
  )
}
