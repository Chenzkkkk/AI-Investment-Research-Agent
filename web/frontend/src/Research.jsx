import React, { useState, useEffect, useRef } from 'react'
import {
  Plus,
  ChevronDown,
  ArrowUpRight,
  ArrowRight,
  SlidersHorizontal,
  RefreshCw,
  Square,
  LoaderCircle,
  History,
  ListChecks,
} from 'lucide-react'
import Markdown from './Markdown'
import { api, post, legacy, taskActive, taskStatus, labelModel, displayNumber } from './shared'
import { ModelSelect, BudgetSelect, chosenModel } from './Settings'

const modes = [
  ['auto', '自动识别'],
  ['ashare', '公司与投资'],
  ['intelligence', '前沿情报'],
]
const ideas = [
  [
    '核查经营质量',
    '分析工业富联（601138.SH）。请查最新财报、公告及行情，核对利润、经营现金流和资本开支，标明口径和反证。',
  ],
  ['对比公司', '比较中际旭创（300308.SZ）和工业富联（601138.SH）最近已披露季度的增长、现金质量与估值风险。'],
  ['追踪产业', '机器人行业最近有哪些可验证的交付数据？区分商业订单、意向与样品，链接原文。'],
]
function Task({ item, refresh, report, clear }) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState('')
  const active = taskActive(item),
    result = item.result,
    usage = result.usage
  const action = async (op) => {
    setError('')
    setBusy(true)
    try {
      await post('/task/' + item.id + '/' + op)
      refresh()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="task-card">
      <div className="task-heading" role="status">
        {active ? <LoaderCircle size={16} className="spin" /> : <ListChecks size={17} />}
        <b>{item.stopping ? '正在停止' : taskStatus[item.status] || item.status}</b>
        <span>{labelModel(item.model)}</span>
      </div>
      <h3>{item.question}</h3>
      <p>{item.progress}</p>
      <div className="usage-line">
        <span>
          模型调用 {usage.model_calls ?? '—'} / {item.limits?.max_model_calls ?? '—'}
        </span>
        <span>输入 {displayNumber(usage.input_tokens, 0)}</span>
        <span>输出 {displayNumber(usage.output_tokens, 0)} token</span>
        {result.evidence_count > 0 && <span>工具记录 {result.evidence_count} 条</span>}
      </div>
      {active ? (
        <div>
          <p className="small muted">关闭网页后，本机服务仍会继续处理。停止请求将在当前调用返回后生效。</p>
          <button className="text-link" disabled={busy || item.stopping} onClick={() => action('cancel')}>
            <Square size={13} /> 停止后续研究
          </button>
        </div>
      ) : (
        <div className="task-actions">
          {result.report_id && (
            <button className="button" onClick={() => report({ kind: 'report', id: result.report_id })}>
              打开研究报告 <ArrowUpRight size={16} />
            </button>
          )}
          {['partial', 'failed', 'interrupted', 'cancelled'].includes(item.status) && (
            <button className="button secondary" disabled={busy} onClick={() => action('resume')}>
              {item.mode === 'intelligence' ? '用剩余预算重试' : '继续研究'} <RefreshCw size={15} />
            </button>
          )}
          <button className="text-link" onClick={clear}>
            以此问题新建研究 <ArrowRight size={14} />
          </button>
        </div>
      )}
      {error && (
        <div className="notice error" role="alert">
          {error}
        </div>
      )}
      {result.report && (
        <div className="task-preview">
          <Markdown>{result.report.slice(0, 700) + (result.report.length > 700 ? '…' : '')}</Markdown>
        </div>
      )}
    </div>
  )
}

export default function Research(props) {
  const { data, preferences, settingsOpen, report, intent, setIntent, onTasks, availability } = props
  const [mode, setMode] = useState(intent.mode || data.profile.mode || 'auto'),
    [style, setStyle] = useState(data.profile.style || 'value')
  const [draft, setDraft] = useState(intent.draft || '')
  const [id, setId] = useState(() => intent.id ?? sessionStorage.getItem('zhiheng.task') ?? '')
  const [task, setTask] = useState(null),
    [epoch, setEpoch] = useState(0)
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(''),
    [pollError, setPollError] = useState('')
  const [constraintsOpen, setConstraintsOpen] = useState(false)
  const [constraints, setConstraints] = useState(data.profile.constraints || {})
  const [include, setInclude] = useState(false)
  const model = chosenModel(data, preferences)
  const active = Boolean(id && !task) || taskActive(task)
  const ready =
    model?.configured &&
    availability[model.id] !== false &&
    (!model.id.endsWith('terra') || availability[model.id])
  const box = useRef(null)
  function select(next, question = '') {
    setTask(null)
    setId(next)
    setDraft(question)
    setError('')
    setPollError('')
    setIntent((p) => ({ ...p, draft: question, id: next, mode }))
    if (next) sessionStorage.setItem('zhiheng.task', next)
    else {
      sessionStorage.removeItem('zhiheng.task')
      box.current?.focus()
    }
  }
  useEffect(() => {
    if (!id) return
    const ctl = new AbortController()
    let timer = null
    async function poll() {
      try {
        const item = await api('/task/' + id, { signal: ctl.signal })
        if (ctl.signal.aborted) return
        setTask(item)
        setPollError('')
        if (item.mode) setMode(item.mode)
        if (taskActive(item)) timer = setTimeout(poll, document.hidden ? 6000 : 1750)
        else
          api('/tasks', { signal: ctl.signal })
            .then(onTasks)
            .catch(() => {})
      } catch (e) {
        if (ctl.signal.aborted) return
        if (e.status === 404) {
          select('')
          setError(e.message)
          return
        }
        setPollError('进度暂时无法读取，正在重连。')
        timer = setTimeout(poll, 4500)
      }
    }
    poll()
    return () => {
      ctl.abort()
      clearTimeout(timer)
    }
  }, [id, epoch])
  async function submit(e) {
    e.preventDefault()
    if (!draft.trim() || busy || active || !ready) return
    setBusy(true)
    setError('')
    try {
      const item = await post('/research', {
        question: draft,
        mode,
        style,
        model: model.id,
        budget: preferences.budget || 'standard',
        constraints: include && mode !== 'intelligence' ? constraints : {},
        sources: { ...data.sources, ...preferences.sources },
        reasoning_effort: preferences.reasoning_effort || 'high',
        conversation_id: task?.conversation_id || null,
      })
      select(item.id)
      api('/tasks')
        .then(onTasks)
        .catch(() => {})
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="workspace-page research-page">
      <div className="workspace-heading">
        <div>
          <h1>研究对话</h1>
          <p>先核对事实，再检验你的判断。</p>
        </div>
        <button className="button secondary" disabled={busy} onClick={() => select('')}>
          <Plus size={16} />
          新建研究
        </button>
      </div>
      <div className="dialog-grid">
        <section className="dialog-main">
          {pollError && (
            <div className="notice error" role="alert">
              {pollError}
            </div>
          )}
          {!!id && !task && (
            <div className="task-card">
              <LoaderCircle size={16} className="spin" /> 正在读取进度
            </div>
          )}
          {task && (
            <Task
              key={id}
              item={task}
              report={report}
              refresh={() => setEpoch((n) => n + 1)}
              clear={() => select('', task.question)}
            />
          )}
          {!active && (
            <div className="panel compose">
              <div className="research-tabs" role="tablist" aria-label="研究类型">
                {modes.map(([key, label]) => (
                  <button role="tab" aria-selected={mode === key} key={key} onClick={() => setMode(key)}>
                    {label}
                  </button>
                ))}
              </div>
              <form onSubmit={submit}>
                <textarea
                  ref={box}
                  maxLength={8000}
                  rows={6}
                  aria-label="研究问题"
                  placeholder={task ? '继续追问这份研究…' : '告诉知衡想研究的公司、行业，或需要验证的判断…'}
                  value={draft}
                  onChange={(e) => {
                    setDraft(e.target.value)
                    setIntent((p) => ({ ...p, draft: e.target.value }))
                  }}
                  disabled={busy}
                  onKeyDown={(e) => {
                    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && !e.nativeEvent.isComposing)
                      e.currentTarget.form.requestSubmit()
                  }}
                />
                <div className="compose-controls">
                  <ModelSelect {...props} />
                  <BudgetSelect {...props} />
                  <button
                    type="button"
                    className="icon-button"
                    title="研究参数"
                    onClick={settingsOpen}
                    aria-label="研究参数"
                  >
                    <SlidersHorizontal size={17} />
                  </button>
                  <button className="button" type="submit" disabled={!draft.trim() || busy || !ready}>
                    {busy ? <LoaderCircle size={16} className="spin" /> : task ? '继续追问' : '开始研究'}
                    <ArrowUpRight size={17} />
                  </button>
                </div>
              </form>
              {!ready && (
                <p className="warning">
                  模型尚未配置或当前账号不可见。
                  <button className="text-link" onClick={settingsOpen}>
                    检查模型设置
                  </button>
                </p>
              )}
              {mode !== 'intelligence' && (
                <>
                  <div className="compose-options">
                    <label>
                      投资偏好{' '}
                      <select aria-label="投资偏好" value={style} onChange={(e) => setStyle(e.target.value)}>
                        {Object.entries(data.profiles).map(([k, p]) => (
                          <option key={k} value={k}>
                            {p.label} · {p.horizon}
                          </option>
                        ))}
                      </select>
                    </label>
                    <button
                      className="text-link"
                      onClick={() => setConstraintsOpen((v) => !v)}
                      aria-expanded={constraintsOpen}
                    >
                      {include ? '本次附带投资约束' : '投资约束（可选）'} <ChevronDown size={15} />
                    </button>
                  </div>
                  {constraintsOpen && (
                    <div className="private-fields">
                      <label>
                        <input
                          type="checkbox"
                          checked={include}
                          onChange={(e) => setInclude(e.target.checked)}
                        />{' '}
                        将以下约束附在本次请求中，发送给所选模型
                      </label>
                      <div className="constraint-fields">
                        <label>
                          投资期限
                          <input
                            value={constraints.horizon || ''}
                            onChange={(e) => setConstraints({ ...constraints, horizon: e.target.value })}
                            placeholder="1—3 年"
                          />
                        </label>
                        <label>
                          风险承受
                          <select
                            value={constraints.risk || '未提供'}
                            onChange={(e) => setConstraints({ ...constraints, risk: e.target.value })}
                          >
                            {['未提供', '较低', '中等', '较高'].map((v) => (
                              <option key={v}>{v}</option>
                            ))}
                          </select>
                        </label>
                        <label>
                          流动性需要
                          <input
                            value={constraints.liquidity || ''}
                            onChange={(e) => setConstraints({ ...constraints, liquidity: e.target.value })}
                          />
                        </label>
                      </div>
                    </div>
                  )}
                </>
              )}
              <p className="compose-note">
                {task && mode !== 'intelligence'
                  ? '追问会附上同一会话的历史摘要。'
                  : '提交后会调用所选模型，可能产生费用。'}{' '}
                {mode === 'intelligence' ? '情报模式按独立问题检索本机资料。' : '请勿填写密码或账户标识。'}{' '}
                Ctrl + Enter 提交
              </p>
              {error && (
                <p className="notice error" role="alert">
                  {error}
                </p>
              )}
            </div>
          )}
          {!task && !id && (
            <div className="idea-list">
              {ideas.map(([t, q]) => (
                <button
                  key={t}
                  onClick={() => {
                    setDraft(q)
                    box.current?.focus()
                  }}
                >
                  <span>{t}</span>
                  <ArrowUpRight size={16} />
                </button>
              ))}
            </div>
          )}
        </section>
        <aside className="panel history-pane">
          <div className="panel-title">
            <h2>
              <History />
              最近任务
            </h2>
            <button
              className="icon-button"
              aria-label="刷新任务列表"
              onClick={() =>
                api('/tasks')
                  .then(onTasks)
                  .catch((e) => setError(e.message))
              }
            >
              <RefreshCw size={14} />
            </button>
          </div>
          <div className="task-history">
            {data.tasks.map((t) => (
              <button
                key={t.id}
                aria-pressed={t.id === id}
                onClick={() => {
                  if (t.id !== id) select(t.id)
                }}
              >
                <b>{t.question}</b>
                <small>
                  {taskStatus[t.id === id && task ? task.status : t.status]} ·{' '}
                  {new Date(t.updated * 1000).toLocaleDateString('zh-CN')}{' '}
                  {t.model && ' · ' + labelModel(t.model)}
                </small>
              </button>
            ))}
            {!data.tasks.length && <p className="quiet-empty">还没有研究任务。</p>}
          </div>
          <a className="text-link" href={legacy('A股联合研究')} target="_blank" rel="noreferrer">
            专业研究工具 <ArrowUpRight size={14} />
          </a>
        </aside>
      </div>
    </div>
  )
}
