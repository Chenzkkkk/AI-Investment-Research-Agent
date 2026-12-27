import React, { useEffect, useState } from 'react'
import { ArrowUpRight, Search, LoaderCircle } from 'lucide-react'
import { api, legacy, day, useModalFocus } from './shared'
export default function Intelligence({ research, report }) {
  const [data, setData] = useState(null),
    [query, setQuery] = useState(''),
    [domain, setDomain] = useState('全部'),
    [error, setError] = useState(''),
    [selected, setSelected] = useState(null)
  const eventRef = useModalFocus(Boolean(selected), () => setSelected(null))
  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(
      () =>
        api('/intelligence?q=' + encodeURIComponent(query) + '&domain=' + encodeURIComponent(domain), {
          signal: controller.signal,
        })
          .then((x) => {
            setData(x)
            setError('')
          })
          .catch((e) => {
            if (e.name !== 'AbortError') setError(e.message)
          }),
      180,
    )
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [query, domain])
  const open = async (id) => {
    try {
      setSelected(await api('/intelligence/' + id))
    } catch (e) {
      setError(e.message)
    }
  }
  return (
    <div data-ui className="workspace-page intelligence-page">
      <div className="workspace-breadcrumb">
        研究空间 <span>/</span> 前沿情报
      </div>
      <div className="workspace-heading">
        <div>
          <h1>前沿情报</h1>
          <p>政策、科技、产品与商业化。把新进展，放回原始语境。</p>
        </div>
        <a className="button secondary" href={legacy('前沿情报')} target="_blank" rel="noreferrer">
          完整情报工作区 <ArrowUpRight size={16} />
        </a>
      </div>
      <div className="public-example-action">
        <button className="text-link" onClick={() => report({ kind: 'example', id: 'intelligence' })}>
          阅读公开情报样例 <ArrowUpRight size={16} />
        </button>
      </div>
      <div className="library-toolbar">
        <label className="search-field">
          <Search size={17} />
          <input
            placeholder="搜索事件、机构或关键词"
            aria-label="搜索前沿情报"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <select aria-label="筛选领域" value={domain} onChange={(e) => setDomain(e.target.value)}>
          {['全部', ...(data?.domains || [])].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        <span className="small muted">读取本机已收录资料</span>
      </div>
      {error && <div className="notice error">{error}</div>}
      {!data ? (
        <div className="loading-state">
          <LoaderCircle className="spin" />
        </div>
      ) : (
        <div className="intelligence-grid">
          {data.events.map((e, i) => (
            <button className="intelligence-card" key={e.id} onClick={() => open(e.id)}>
              <div className="report-entry-meta">
                <span>{e.domain}</span>
                <time>{day(e.date)}</time>
              </div>
              <h2>{e.title}</h2>
              <p>{e.summary}</p>
              <div className="intelligence-card-foot">
                <span>{e.status}</span>
                <ArrowUpRight size={19} />
              </div>
            </button>
          ))}
          {!data.events.length && (
            <div className="empty-state">没有符合条件的已收录资料。试试其他关键词或领域。</div>
          )}
        </div>
      )}
      {selected && (
        <div className="modal-backdrop" onClick={() => setSelected(null)}>
          <section
            ref={eventRef}
            tabIndex={-1}
            data-ui
            className="event-modal"
            role="dialog"
            aria-modal="true"
            aria-label="情报详情"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              className="modal-close icon-button"
              onClick={() => setSelected(null)}
              aria-label="关闭情报详情"
            >
              <X />
            </button>
            <h2>{selected.title}</h2>
            <p>{selected.analysis?.summary_zh || '中文整理尚未完成，下方保留原始资料。'}</p>
            {selected.analysis?.facts?.length > 0 && (
              <div>
                <h3>事实与出处</h3>
                {selected.analysis.facts.map((f, i) => (
                  <p key={i}>{f.text}</p>
                ))}
              </div>
            )}
            <h3>回到原始资料</h3>
            {selected.articles.map((a, i) => (
              <a className="event-source" key={i} href={a.url} target="_blank" rel="noreferrer">
                {a.title}
                <ArrowUpRight size={16} />
              </a>
            ))}
            <button
              className="button"
              onClick={() => {
                setSelected(null)
                research('请基于原始材料深入研究：' + selected.title, 'intelligence')
              }}
            >
              深入研究这条线索 <ArrowUpRight size={17} />
            </button>
          </section>
        </div>
      )}
    </div>
  )
}
