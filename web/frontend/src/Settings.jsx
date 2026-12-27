import React, { useState } from 'react'
import { X, ArrowUpRight, RefreshCw, ShieldCheck } from 'lucide-react'
import { post, labelModel, legacy, useModalFocus } from './shared'

export const budgets = { quick: '快速核验', standard: '标准研究', deep: '深度研究' }
export function chosenModel(data, preferences) {
  return (
    data.models.find((m) => m.id === (preferences.model || data.model)) ||
    data.models.find((m) => m.id === data.model)
  )
}
export function ModelSelect({ data, preferences, updatePreferences, availability, disabled }) {
  const current = chosenModel(data, preferences)
  return (
    <select
      aria-label="研究模型"
      disabled={disabled}
      value={current.id}
      onChange={(e) => updatePreferences({ model: e.target.value })}
    >
      {data.models.map((m) => (
        <option
          key={m.id}
          value={m.id}
          disabled={
            !m.configured || availability[m.id] === false || (m.id.endsWith('terra') && !availability[m.id])
          }
        >
          {labelModel(m.id)}
          {!m.configured
            ? ' · 缺凭证'
            : availability[m.id] === false
              ? ' · 账号不可见'
              : availability[m.id] === true
                ? ' · 已检测'
                : m.id.endsWith('terra')
                  ? ' · 待检测'
                  : ''}
        </option>
      ))}
    </select>
  )
}
export function BudgetSelect({ data, preferences, updatePreferences, disabled }) {
  return (
    <select
      aria-label="研究预算"
      disabled={disabled}
      value={preferences.budget || 'standard'}
      onChange={(e) => updatePreferences({ budget: e.target.value })}
    >
      {Object.entries(budgets).map(([key, text]) => (
        <option key={key} value={key}>
          {text} · {data.budgets[key].max_model_calls} 次上限
        </option>
      ))}
    </select>
  )
}
export function Settings(props) {
  const { data, close, preferences, updatePreferences, availability, setAvailability } = props
  const ref = useModalFocus(true, close)
  const [busy, setBusy] = useState(false),
    [error, setError] = useState('')
  const limit = data.budgets[preferences.budget || 'standard']
  async function check() {
    setBusy(true)
    setError('')
    try {
      setAvailability((await post('/models/check')).models)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="modal-backdrop" onClick={close}>
      <section
        tabIndex={-1}
        ref={ref}
        className="settings-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="settings-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-heading">
          <h2 id="settings-title">研究设置</h2>
          <button className="icon-button" onClick={close} aria-label="关闭设置">
            <X />
          </button>
        </div>
        <p className="muted">自动保存，下一次研究生效。恢复任务沿用原设置。</p>
        <label className="field-label">
          研究模型
          <ModelSelect {...props} />
        </label>
        <button className="text-link check-model" onClick={check} disabled={busy}>
          <RefreshCw className={busy ? 'spin' : ''} size={14} />{' '}
          {busy ? '正在读取模型列表' : '检测 OpenAI 模型权限'}
        </button>
        {error && (
          <p className="notice error" role="alert">
            {error}
          </p>
        )}
        {Object.keys(availability).length > 0 && (
          <div className="model-results" role="status">
            {Object.entries(availability).map(([k, v]) => (
              <div key={k}>
                {labelModel(k)}
                <span>{v ? '列表可见' : '不可用'}</span>
              </div>
            ))}
          </div>
        )}
        <div className="pair-fields">
          <label className="field-label">
            研究预算
            <BudgetSelect {...props} />
          </label>
          <label className="field-label">
            推理强度
            <select
              value={preferences.reasoning_effort || 'high'}
              onChange={(e) => updatePreferences({ reasoning_effort: e.target.value })}
            >
              <option value="low">低</option>
              <option value="high">高</option>
              <option value="max">最高</option>
            </select>
          </label>
        </div>
        <p className="small muted">
          每项任务最多调用模型 {limit.max_model_calls} 次，输入预估上限{' '}
          {(limit.input_limit / 10000).toFixed(1)} 万、输出上限 {(limit.output_limit / 10000).toFixed(1)} 万
          token。实际费用以服务方账单为准。
        </p>
        <div className="settings-sources">
          <h3>研究取数范围</h3>
          {[
            ['public', '公开数据'],
            ['ifind', 'iFinD 专业数据'],
            ['miaoxiang', '妙想 Skills 与 MCP'],
            ['choice', 'Choice 专业数据'],
          ].map(([key, name]) => (
            <label className="switch-row" key={key}>
              <span>{name}</span>
              <input
                type="checkbox"
                checked={preferences.sources?.[key] ?? data.sources[key] ?? false}
                onChange={(e) =>
                  updatePreferences({
                    sources: { ...data.sources, ...preferences.sources, [key]: e.target.checked },
                  })
                }
              />
            </label>
          ))}
        </div>
        <p className="small muted">
          工作台看盘单独使用公开行情，可通过本地 ENABLE_PUBLIC_DATA 关闭。专业数据源需已有权限。
        </p>
        <p className="small muted">
          <ShieldCheck size={14} />{' '}
          密钥只由本机后端读取。发起研究会向所选模型发送问题、相关对话和工具证据。复盘笔记默认保存在本机。
        </p>
        <a className="text-link" href={legacy('数据与技能')} target="_blank" rel="noreferrer">
          数据与技能工作区 <ArrowUpRight size={14} />
        </a>
      </section>
    </div>
  )
}
