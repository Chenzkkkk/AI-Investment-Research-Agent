import React, { Component, lazy, Suspense, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Plus,
  Sun,
  Moon,
  Menu,
  X,
  Settings2,
  ArrowUpRight,
  RefreshCw,
  BookOpen,
  LoaderCircle,
} from 'lucide-react'
import { api, legacy, readRoute, Mark, taskActive } from './shared'
import Desk from './Desk'
import { Settings } from './Settings'
import './style.css'
import './workspace.css'

const Guide = lazy(() => import('./Home'))
const Research = lazy(() => import('./Research'))
const Library = lazy(() => import('./Library'))
const Report = lazy(() => import('./Report'))
const Intelligence = lazy(() => import('./Intelligence'))

function stored(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) || fallback
  } catch {
    return fallback
  }
}
class Boundary extends Component {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    return this.state.failed ? (
      <div className="error-state">
        <h2>这个页面没能完整加载</h2>
        <button className="button" onClick={() => location.reload()}>
          重新载入
        </button>
      </div>
    ) : (
      this.props.children
    )
  }
}
function App() {
  const [route, setRoute] = useState(readRoute)
  const [data, setData] = useState(null),
    [error, setError] = useState('')
  const [theme, setTheme] = useState(document.documentElement.dataset.theme)
  const [menu, setMenu] = useState(false),
    [settingsOpen, setSettingsOpen] = useState(false)
  const [intent, setIntent] = useState({ draft: '', id: null, mode: null, epoch: 0 })
  const [preferences, setPreferences] = useState(() =>
    stored('zhiheng.preferences.v3', stored('zhiheng.preferences.v2', {})),
  )
  const [availability, setAvailability] = useState({})
  useEffect(() => {
    const ctl = new AbortController()
    api('/bootstrap', { signal: ctl.signal })
      .then((x) => {
        setData(x)
        setError('')
      })
      .catch((e) => {
        if (e.name !== 'AbortError') setError(e.message)
      })
    return () => ctl.abort()
  }, [route.page])
  useEffect(() => {
    const change = () => {
      setRoute(readRoute())
      setMenu(false)
      window.scrollTo({ top: 0, behavior: 'instant' })
    }
    const close = (e) => {
      if (e.key === 'Escape') setMenu(false)
    }
    window.addEventListener('hashchange', change)
    document.addEventListener('keydown', close)
    return () => {
      window.removeEventListener('hashchange', change)
      document.removeEventListener('keydown', close)
    }
  }, [])
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try {
      localStorage.setItem('zhiheng.theme.v3', theme)
    } catch {}
  }, [theme])
  function go(page, extra = {}) {
    location.hash = page + (extra.id ? '/' + extra.kind + '/' + extra.id : '')
    setMenu(false)
  }
  function research(q = '', mode = 'ashare', id = '') {
    setIntent((prev) => ({ draft: q, id, mode, epoch: prev.epoch + 1 }))
    if (!id) sessionStorage.removeItem('zhiheng.task')
    else sessionStorage.setItem('zhiheng.task', id)
    go('research')
  }
  const report = (r) => go('report', { kind: r.kind, id: r.id })
  const updatePreferences = (values) => {
    const next = { ...preferences, ...values }
    setPreferences(next)
    try {
      localStorage.setItem('zhiheng.preferences.v3', JSON.stringify(next))
    } catch {}
  }
  const shared = {
    data,
    go,
    research,
    report,
    preferences,
    updatePreferences,
    availability,
    setAvailability,
    settingsOpen: () => setSettingsOpen(true),
  }
  const menuItems = [
    ['home', '工作台'],
    ['research', '研究对话'],
    ['reports', '研究档案'],
    ['intelligence', '前沿情报'],
    ['guide', '研究指南'],
  ]
  return (
    <div className="app-shell">
      <a
        className="skip-link"
        href="#main-content"
        onClick={(e) => {
          e.preventDefault()
          document.getElementById('main-content')?.focus()
        }}
      >
        跳到主要内容
      </a>
      <header data-ui className="site-header">
        <button className="wordmark" onClick={() => go('home')} aria-label="知衡首页">
          <Mark />
          <span>知衡</span>
          <i />
          <small>独立投资研究室</small>
        </button>
        <nav id="primary-navigation" className={menu ? 'open' : ''} aria-label="主导航">
          {menuItems.map(([page, label]) => {
            const current = page === route.page || (page === 'reports' && route.page === 'report')
            return (
              <button
                key={page}
                aria-current={current ? 'page' : undefined}
                className={current ? 'nav-active' : ''}
                onClick={() => go(page)}
              >
                {label}
                {page === 'research' && data?.tasks?.some(taskActive) && <i className="busy-dot" />}
              </button>
            )
          })}
        </nav>
        <div className="header-actions">
          <button
            className="icon-button theme-button"
            title="切换主题"
            onClick={() => setTheme((t) => (t === 'light' ? 'dark' : 'light'))}
            aria-label={theme === 'light' ? '切换深色模式' : '切换浅色模式'}
          >
            {theme === 'light' ? <Moon size={17} /> : <Sun size={17} />}
          </button>
          <button
            className="icon-button"
            title="研究设置"
            onClick={() => setSettingsOpen(true)}
            aria-label="研究设置"
            disabled={!data}
          >
            <Settings2 size={18} />
          </button>
          <button className="header-cta" onClick={() => research('', 'auto')}>
            新建研究 <Plus size={16} />
          </button>
          <button
            className="icon-button mobile-menu"
            aria-expanded={menu}
            aria-controls="primary-navigation"
            onClick={() => setMenu(!menu)}
            aria-label={menu ? '收起导航' : '展开导航'}
          >
            {menu ? <X /> : <Menu />}
          </button>
        </div>
      </header>
      {error && (
        <div className="error-state" role="alert">
          <h1>暂时无法连接研究空间</h1>
          <p>{error}</p>
          <button className="button" onClick={() => location.reload()}>
            重新连接 <RefreshCw size={15} />
          </button>
        </div>
      )}
      {!data && !error ? (
        <div className="loading-state">
          <Mark />
          <p>正在打开研究空间</p>
        </div>
      ) : (
        data && (
          <main id="main-content" tabIndex={-1} className="page-transition" key={route.page}>
            <Boundary>
              <Suspense
                fallback={
                  <div className="loading-state">
                    <LoaderCircle className="spin" />
                  </div>
                }
              >
                {route.page === 'home' && <Desk {...shared} />}
                {route.page === 'guide' && <Guide {...shared} />}
                {route.page === 'research' && (
                  <Research
                    key={intent.epoch}
                    {...shared}
                    intent={intent}
                    setIntent={setIntent}
                    onTasks={(tasks) => setData((d) => ({ ...d, tasks }))}
                  />
                )}
                {route.page === 'reports' && <Library {...shared} />}
                {route.page === 'intelligence' && <Intelligence {...shared} />}
                {route.page === 'report' && (
                  <Report
                    key={route.kind + route.id}
                    route={route}
                    back={() => go('reports')}
                    research={research}
                    favorites={data.favorites || []}
                    onFavorites={(favorites) => setData((d) => ({ ...d, favorites }))}
                  />
                )}
                {route.page === 'notfound' && (
                  <div className="not-found">
                    <BookOpen />
                    <h1>页面不存在</h1>
                    <button className="button" onClick={() => go('home')}>
                      返回工作台
                    </button>
                  </div>
                )}
              </Suspense>
            </Boundary>
          </main>
        )
      )}
      <footer className="site-footer">
        <div>
          <Mark />
          <span>知衡</span>
          <small>独立投资研究室</small>
        </div>
        <p>本机单用户 · 行情可能延迟 · 不执行交易</p>
        <a href={legacy('财务建模')} target="_blank" rel="noreferrer">
          专业工具 <ArrowUpRight size={14} />
        </a>
      </footer>
      {settingsOpen && data && <Settings {...shared} close={() => setSettingsOpen(false)} />}
    </div>
  )
}
createRoot(document.getElementById('root')).render(<App />)
