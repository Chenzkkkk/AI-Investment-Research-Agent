import React, { useState } from 'react'
import { X, ArrowUpRight, BookOpen, NotebookPen } from 'lucide-react'
import { post, formatTime, useModalFocus, displayNumber } from './shared'
export function NoteEditor({ code, desk, previous, close, onSave }) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState('')
  const ref = useModalFocus(true, close)
  async function save(e) {
    e.preventDefault()
    const values = Object.fromEntries(new FormData(e.currentTarget))
    values.review_on = values.review_on || null
    values.review_of = previous?.id || null
    setBusy(true)
    try {
      await post('/notes/' + code, values)
      onSave()
      close()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="modal-backdrop">
      <section
        className="settings-modal editor"
        ref={ref}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby="review-header"
      >
        <div className="modal-heading">
          <h2 id="review-header">
            {previous ? '复盘' : '记录判断'} · {code}
          </h2>
          <button aria-label="关闭笔记" className="icon-button" onClick={close}>
            <X />
          </button>
        </div>
        {previous && (
          <div className="prior-note">
            <small>{formatTime(previous.created)} 的判断</small>
            <p>{previous.thesis}</p>
            {previous.invalidation && <p>失效条件 · {previous.invalidation}</p>}
          </div>
        )}
        <form onSubmit={save}>
          <label className="field-label">
            {previous ? '复盘结论与新证据' : '我的判断与依据'}
            <textarea
              required
              rows={4}
              maxLength={1200}
              name="thesis"
              placeholder={
                previous ? '哪些假设得到验证？哪里判断错了？' : '订单能否转成现金流？记录支持判断的证据。'
              }
            />
          </label>
          <label className="field-label">
            什么情况会推翻判断
            <textarea
              rows={2}
              maxLength={600}
              name="invalidation"
              placeholder="例如，应收增速连续两个季度高于营收增速"
            />
          </label>
          <label className="field-label">
            下次复盘日期（可选）
            <input type="date" name="review_on" min={desk.today} />
          </label>
          <p className="muted small">
            保存为本地记录，保留每次判断及最近报价的原始时间。到期后在工作台提示。
          </p>
          {error && (
            <p className="notice error" role="alert">
              {error}
            </p>
          )}
          <button disabled={busy} className="button">
            {busy ? '保存中' : '保存记录'}
            <NotebookPen size={15} />
          </button>
        </form>
      </section>
    </div>
  )
}
export function Journal({ desk, selected, choose, write, research, quote }) {
  const [filter, setFilter] = useState('all')
  const due = (n) => !n.reviewed && n.review_on && n.review_on <= desk.today
  const count = desk.notes.filter(due).length
  const notes = desk.notes.filter(
    (n) => filter === 'all' || (filter === 'due' ? due(n) : n.symbol === selected),
  )
  const draft = (n) =>
    [
      '请重新核验 ' +
        n.symbol +
        '。以下是我在 ' +
        n.created.slice(0, 10) +
        ' 记录的主观看法，请查最新披露与行情，分别列出支持、反对和仍未知的证据。',
      n.thesis,
      n.invalidation && '原定失效条件是 ' + n.invalidation,
    ]
      .filter(Boolean)
      .join('\n')
  return (
    <section className="panel journal">
      <div className="panel-title">
        <h2>
          <BookOpen />
          复盘日志
        </h2>
        <button className="text-link" onClick={() => write(selected)}>
          记一笔 <NotebookPen size={15} />
        </button>
      </div>
      <div className="segmented">
        {[
          ['all', '全部'],
          ['symbol', '当前个股'],
          ['due', '到期 ' + count],
        ].map(([key, t]) => (
          <button key={key} aria-pressed={key === filter} onClick={() => setFilter(key)}>
            {t}
          </button>
        ))}
      </div>
      {!notes.length && (
        <div className="quiet-empty">
          {filter === 'due' ? '没有到期的复盘。' : '记录依据、失效条件与复盘日期，日后对照原判断。'}
        </div>
      )}
      <div className="notes">
        {notes.map((n) => (
          <article key={n.id}>
            <div className="note-meta">
              <button onClick={() => choose(n.symbol)}>
                {quote[n.symbol]?.name || n.symbol} <ArrowUpRight size={13} />
              </button>
              <time>{formatTime(n.created)}</time>
              <span className={due(n) ? 'due' : ''}>
                {n.reviewed
                  ? '已复盘'
                  : n.review_on
                    ? '复盘 ' + n.review_on
                    : n.review_of
                      ? '复盘结论'
                      : '观察'}
              </span>
            </div>
            <p>{n.thesis}</p>
            {n.invalidation && <p className="muted">失效条件 · {n.invalidation}</p>}
            {n.price_time && (
              <small>
                记录时的参考价 {displayNumber(n.price)} 元 · 报价时间 {formatTime(n.price_time)}
              </small>
            )}
            <div className="note-actions">
              {!n.reviewed && (
                <button className="text-link" onClick={() => write(n.symbol, n)}>
                  写复盘
                </button>
              )}
              <button className="text-link" onClick={() => research(draft(n))}>
                带入研究草稿 <ArrowUpRight size={14} />
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}
