import React, { useEffect, useRef } from 'react'
export async function api(path, options = {}) {
  const response = await fetch('/api' + path, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options.headers },
  })
  let data
  try {
    data = await response.json()
  } catch {
    throw Error('服务暂时不可用，请检查本地服务或刷新页面。')
  }
  if (!response.ok)
    throw Object.assign(Error(typeof data.detail === 'string' ? data.detail : '暂时无法读取，请稍后重试。'), {
      status: response.status,
    })
  return data
}
export const post = (path, data, signal) =>
  api(path, { method: 'POST', body: data === undefined ? undefined : JSON.stringify(data), signal })
export const labelModel = (id) =>
  id?.startsWith('gpt-')
    ? id.replace('gpt-', 'GPT-').replace(/-([a-z])([a-z]+)$/i, (_, c, end) => ' ' + c.toUpperCase() + end)
    : id === 'deepseek-flash'
      ? 'DeepSeek Flash'
      : id
export const taskStatus = {
  running: '正在研究',
  queued: '等待启动',
  completed: '已归档',
  partial: '待补查',
  failed: '研究失败',
  cancelled: '已停止',
  interrupted: '已中断',
}
export const taskActive = (t) => t?.stopping || ['running', 'queued'].includes(t?.status)
export const formatTime = (date) => (date ? date.slice(0, 16).replace('T', ' ') : '时间待核验')
export const displayNumber = (n, d = 2) =>
  n == null || !Number.isFinite(n)
    ? '—'
    : (n === 0 ? 0 : n).toLocaleString('zh-CN', { minimumFractionDigits: d, maximumFractionDigits: d })
export const pct = (n) => (n == null ? '—' : (n > 0 ? '+' : '') + displayNumber(n) + '%')
export const trend = (n) => (n > 0 ? 'gain' : n < 0 ? 'loss' : 'flat')
export const legacy = (workspace = '研究对话') =>
  `http://127.0.0.1:8502/?workspace=${encodeURIComponent(workspace)}`
export const day = (s) => String(s || '日期待核实').slice(0, 10)
export const categoryName = (c) => (c === 'intelligence' ? '前沿情报' : '公司与投资')
export const readRoute = () => {
  const [page, kind, id] = location.hash.slice(1).split('/')
  return ['home', 'guide', 'research', 'reports', 'intelligence', 'report'].includes(page)
    ? { page, kind, id }
    : { page: page ? 'notfound' : 'home' }
}
export function Mark() {
  return (
    <svg viewBox="0 0 38 38" fill="none" aria-hidden="true">
      <path d="M5 9h26L7 29h26M19 4v30" stroke="currentColor" strokeWidth="1.7" />
      <circle cx="31" cy="9" r="2.5" fill="currentColor" />
    </svg>
  )
}
export function useModalFocus(open, onClose) {
  const ref = useRef(null)
  useEffect(() => {
    if (!open || !ref.current) return
    const previous = document.activeElement,
      overflow = document.body.style.overflow
    const node = ref.current
    const elements = () =>
      Array.from(
        node.querySelectorAll(
          'button:not(:disabled),a[href],input:not(:disabled),select:not(:disabled),textarea:not(:disabled),[tabindex="0"]',
        ),
      )
    ;(elements()[0] || node).focus()
    document.body.style.overflow = 'hidden'
    const key = (e) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        onClose()
      }
      if (e.key === 'Tab') {
        const list = elements()
        if (!list.length) {
          e.preventDefault()
          node.focus()
          return
        }
        const first = list[0],
          last = list[list.length - 1]
        if (!node.contains(document.activeElement)) {
          e.preventDefault()
          first.focus()
        } else if (e.shiftKey && document.activeElement === first) {
          e.preventDefault()
          last.focus()
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault()
          first.focus()
        }
      }
    }
    document.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('keydown', key)
      document.body.style.overflow = overflow
      if (previous?.isConnected) previous.focus()
    }
  }, [open])
  return ref
}
