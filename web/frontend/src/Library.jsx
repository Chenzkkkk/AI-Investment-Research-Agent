import React, { useState } from 'react'
import { ArrowUpRight, ArrowRight, Search, Plus, FileText, Star } from 'lucide-react'
import { day, categoryName } from './shared'
export default function Library({ data, report, research }) {
  const [query, setQuery] = useState(''),
    [category, setCategory] = useState('all'),
    [page, setPage] = useState(1),
    [onlyFavorites, setOnlyFavorites] = useState(false)
  const rows = data.reports.filter(
    (r) =>
      (category === 'all' || category === r.category) &&
      (r.title + r.summary).toLowerCase().includes(query.toLowerCase()) &&
      (!onlyFavorites || (data.favorites || []).includes(r.kind + ':' + r.id)),
  )
  return (
    <div data-ui className="workspace-page library-page">
      <div className="workspace-breadcrumb">
        研究空间 <span>/</span> 研究档案
      </div>
      <div className="workspace-heading">
        <div>
          <h1>研究档案</h1>
          <p>{data.counts.total} 份本地研究，保留结论、出处与当时的判断。</p>
        </div>
        <button className="button" onClick={() => research('')}>
          新建研究 <Plus size={17} />
        </button>
      </div>
      <div className="library-toolbar">
        <div className="research-tabs" role="tablist" aria-label="报告分类">
          {[
            ['all', '全部'],
            ['ashare', '公司与投资'],
            ['intelligence', '前沿情报'],
          ].map(([k, label]) => (
            <button
              key={k}
              role="tab"
              aria-selected={category === k}
              onClick={() => {
                setCategory(k)
                setPage(1)
              }}
            >
              {label}
              <small>{k === 'all' ? data.counts.total : data.counts[k]}</small>
            </button>
          ))}
        </div>
        <label className="search-field">
          <Search size={17} />
          <input
            value={query}
            placeholder="搜索公司、行业或研究问题"
            aria-label="搜索研究档案"
            onChange={(e) => {
              setQuery(e.target.value)
              setPage(1)
            }}
          />
        </label>
      </div>
      <div className="favorite-filter">
        <button
          className="text-link"
          aria-pressed={onlyFavorites}
          onClick={() => {
            setOnlyFavorites(!onlyFavorites)
            setPage(1)
          }}
        >
          <Star size={14} fill={onlyFavorites ? 'currentColor' : 'none'} /> 只看收藏
        </button>
      </div>
      <div className="library-result-line">
        <span>{rows.length} 份符合条件的研究</span>
        <span>最近归档优先</span>
      </div>
      {rows.slice((page - 1) * 10, page * 10).map((r, i) => (
        <button className="library-report" onClick={() => report(r)} key={r.id}>
          <div className="library-report-icon">
            <FileText size={22} />
          </div>
          <div className="library-report-copy">
            <div className="report-entry-meta">
              <span>{categoryName(r.category)}</span>
              {r.status === 'partial' && <span className="draft-label">研究草稿</span>}
            </div>
            <h2>{r.title}</h2>
            <p>{r.summary}</p>
          </div>
          <div className="library-report-side">
            <time>{day(r.date)}</time>
            <ArrowUpRight size={22} />
          </div>
        </button>
      ))}
      {!rows.length && (
        <div className="empty-state">
          <Search />
          <h2>暂时没有找到这份研究。</h2>
          <p>试试更简短的公司名、行业或关键词。</p>
          <button
            className="text-link"
            onClick={() => {
              setCategory('all')
              setQuery('')
              setPage(1)
              setOnlyFavorites(false)
            }}
          >
            清除筛选 <ArrowRight size={16} />
          </button>
        </div>
      )}
      {rows.length > 10 && (
        <div className="pagination">
          <span>
            {(page - 1) * 10 + 1}—{Math.min(page * 10, rows.length)} / {rows.length}
          </span>
          <button className="button secondary" disabled={page === 1} onClick={() => setPage(page - 1)}>
            上一页
          </button>
          <button
            className="button secondary"
            disabled={page * 10 >= rows.length}
            onClick={() => setPage(page + 1)}
          >
            下一页
          </button>
        </div>
      )}
    </div>
  )
}
