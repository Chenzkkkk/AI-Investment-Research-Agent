import React, { useState } from 'react'
import {
  ArrowUpRight,
  ArrowRight,
  ArrowDown,
  Compass,
  FileText,
  BookOpen,
  Radio,
  ScanLine,
  ShieldCheck,
} from 'lucide-react'

const perspectives = [
  {
    name: '算力与资本',
    title: '技术向前，价值在哪里？',
    body: '从一片硅，到一座数据中心。沿着资本开支、订单与现金流，追问技术进步如何成为商业价值。',
    focus: '工业富联 · AI 服务器',
    question:
      '深度研究工业富联（601138.SH）的AI服务器业务，核验最新已披露订单、收入与现金流，比较资本开支、客户集中及估值风险。区分事实、预期和反面证据，注明数据截止日。',
  },
  {
    name: '光通信与交付',
    title: '跨过热度，寻找兑现。',
    body: '带宽增长是一条线索，产品交付是另一条。区分技术代际、产能承诺与实际确认的收入。',
    focus: '中际旭创 · 光通信',
    question:
      '研究中际旭创（300308.SZ）的光模块业务，核查高速产品商业化、客户需求、库存与现金流，区分订单预期与已实现收入，注明最新材料日期和反证。',
  },
  {
    name: '机器人与现实',
    title: '走出演示，进入工厂。',
    body: '一次出色演示之后，还有可靠性、单位经济与持续采购。回到客户真正愿意付费的地方。',
    focus: '汇川技术 · 工业自动化',
    question:
      '研究汇川技术（300124.SZ）的工业自动化及机器人相关业务，核查实际收入占比、客户价值、毛利率和商业化瓶颈，不将概念关联当成订单。',
  },
]

function ObservationDiagram() {
  return (
    <svg className="observation-diagram" viewBox="0 0 320 240" fill="none" aria-hidden="true">
      <g stroke="currentColor">
        <ellipse cx="160" cy="120" rx="116" ry="86" opacity=".18" />
        <ellipse cx="160" cy="120" rx="80" ry="59" opacity=".28" />
        <ellipse cx="160" cy="120" rx="40" ry="30" opacity=".4" />
        <path d="M24 120h272M160 16v208" strokeDasharray="3 7" opacity=".3" />
        <path d="m160 120 82-61M160 120l57 65" opacity=".7" />
        <path d="m145 120 15-32 15 32-15 32z" fill="currentColor" fillOpacity=".15" />
        <circle cx="160" cy="120" r="4" fill="currentColor" />
        <circle cx="242" cy="59" r="5" fill="currentColor" />
        <circle cx="217" cy="185" r="4" fill="currentColor" />
        <path d="M50 48v-8h8M262 40h8v8M50 192v8h8M262 200h8v-8" opacity=".6" />
      </g>
    </svg>
  )
}

export default function Home({ data, research, report, go }) {
  const [question, setQuestion] = useState(''),
    [lens, setLens] = useState(0)
  const selected = perspectives[lens],
    recent = data.reports.slice(0, 3)
  return (
    <div className="home-page">
      <section className="editorial-hero" aria-labelledby="hero-title">
        <picture>
          <img
            className="hero-art"
            src="/observatory-hero.webp"
            alt="深海岸线上的观测塔，以暖金色灯光照向远方"
            fetchPriority="high"
            width="1774"
            height="887"
          />
        </picture>
        <div className="hero-shade" />
        <div className="hero-topline">
          <span>
            <span className="signal-dot" /> 独立投资研究室
          </span>
          <span>Zhiheng / Research beyond the noise</span>
        </div>
        <div className="hero-copy">
          <div className="hero-kicker">以事实为坐标 · 以长期为尺度</div>
          <h1 id="hero-title">
            穿过噪声
            <br />
            <span>看见价值</span>
          </h1>
          <p>
            从产业的微光，到公司的真实价值。
            <br />
            让每一次投资判断，都有证据可循。
          </p>
          <div className="hero-actions">
            <button className="button hero-button" onClick={() => research('')}>
              开始一项研究 <ArrowUpRight size={18} />
            </button>
            {data.public_example && (
              <button className="hero-example" onClick={() => report({ kind: 'example', id: 'technology' })}>
                阅读研究样例 <ArrowRight size={16} />
              </button>
            )}
          </div>
          <div className="hero-small">
            <ShieldCheck size={14} /> 原始资料可追溯，判断与假设分开呈现
          </div>
        </div>
        <div className="hero-scene-label">
          <span>01 / 价值观测站</span>
          <small>在信息的海面，寻找确定的坐标</small>
        </div>
        <div className="hero-bottom">
          <button
            className="scroll-cue"
            onClick={() =>
              document.getElementById('research-desk')?.scrollIntoView({
                behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
              })
            }
          >
            <ArrowDown size={16} /> 向下探索研究空间
          </button>
          <div className="hero-date">
            <span className="signal-dot" />
            {data.date}
            <span>本地研究空间</span>
          </div>
        </div>
      </section>

      <section className="question-strip" aria-label="快速研究">
        <div>
          <span className="quick-icon">
            <Compass size={20} />
          </span>
          <div>
            <span className="caption-4">下一个值得追问的问题</span>
            <p>从好奇，走向独立判断。</p>
          </div>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            if (question.trim()) research(question.trim())
          }}
        >
          <label className="sr-only" htmlFor="home-question">
            你想研究什么
          </label>
          <input
            id="home-question"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="一家公司、一个行业，或一个待验证的判断"
            maxLength={8000}
          />
          <button type="submit" disabled={!question.trim()} aria-label="带着问题开始研究">
            <ArrowUpRight size={20} />
          </button>
        </form>
      </section>

      <section id="research-desk" className="research-desk reveal-section" aria-labelledby="desk-title">
        <div className="section-heading">
          <div>
            <span className="section-kicker">01 / 研究空间</span>
            <h2 id="desk-title">
              观点会变化，<span>证据值得保留。</span>
            </h2>
          </div>
          <button className="text-link" onClick={() => go('reports')}>
            全部研究档案 <ArrowUpRight size={17} />
          </button>
        </div>
        <div className="desk-stats">
          {[
            ['本地研究档案', data.counts.total, '全部保存在你的研究空间'],
            ['公司与投资', data.counts.ashare, '财务质量、估值与关键风险'],
            ['前沿情报', data.counts.intelligence, '政策、科技与商业化进展'],
          ].map(([label, count, desc]) => (
            <div key={label}>
              <span>{label}</span>
              <strong>
                {count}
                <small>份</small>
              </strong>
              <p>{desc}</p>
            </div>
          ))}
        </div>
        <div className="desk-grid">
          <div className="collection-list">
            <div className="section-line">
              <h3>
                <FileText size={16} /> 最近归档
              </h3>
              <span>保留当时的判断与未知</span>
            </div>
            {recent.length ? (
              recent.map((r, i) => (
                <button className="editorial-report" key={r.kind + ':' + r.id} onClick={() => report(r)}>
                  <span className="report-index">0{i + 1}</span>
                  <div className="report-entry">
                    <div className="report-entry-meta">
                      <span>{r.category === 'intelligence' ? '前沿情报' : '公司与投资'}</span>
                      <time>{String(r.date || '日期待核实').slice(0, 10)}</time>
                      {r.status === 'partial' && <span className="draft-label">草稿</span>}
                    </div>
                    <h3>{r.title}</h3>
                    <p>{r.summary}</p>
                  </div>
                  <ArrowUpRight size={20} />
                </button>
              ))
            ) : (
              <div className="empty-state">
                <BookOpen />
                <h3>第一份研究，从这里开始。</h3>
                <p>结论、原文与未知因素，会一起保存在这里。</p>
                <button className="text-link" onClick={() => research('')}>
                  开始研究 <ArrowRight size={16} />
                </button>
              </div>
            )}
          </div>
          <aside className="study-copy">
            <div className="study-heading">
              <span>
                <Radio size={16} /> 产业观察
              </span>
              <span>Research lens</span>
            </div>
            <ObservationDiagram />
            <div className="study-tabs" role="tablist" aria-label="研究视角">
              {perspectives.map((item, i) => (
                <button
                  role="tab"
                  id={'lens-' + i}
                  aria-controls="study-panel"
                  aria-selected={lens === i}
                  key={item.name}
                  onClick={() => setLens(i)}
                >
                  {item.name}
                </button>
              ))}
            </div>
            <div id="study-panel" role="tabpanel" aria-labelledby={'lens-' + lens}>
              <h3>{selected.title}</h3>
              <p>{selected.body}</p>
              <div className="study-focus">
                <span>研究对象</span>
                <span>{selected.focus}</span>
              </div>
              <button className="text-link" onClick={() => research(selected.question)}>
                从这个问题开始 <ArrowUpRight size={17} />
              </button>
            </div>
          </aside>
        </div>
      </section>

      <section className="perspectives reveal-section" aria-labelledby="perspectives-title">
        <div className="section-heading">
          <div>
            <span className="section-kicker">02 / 研究的方法</span>
            <h2 id="perspectives-title">
              比答案更重要的，<span>是如何提问。</span>
            </h2>
          </div>
          <p>
            不追逐一个结论。
            <br />
            沿着事实，逐层深入。
          </p>
        </div>
        <div className="perspective-grid">
          {[
            [
              ScanLine,
              '01',
              '公司质量',
              '利润之外，\n看看现金的方向。',
              '经营现金流、应收与资本开支，能否支撑账面利润？',
              '分析工业富联的财务质量，重点核对经营现金流、应收账款和资本开支。',
              'cash',
              '财报 → 现金流 → 商业质量',
            ],
            [
              Radio,
              '02',
              '产业进展',
              '从技术突破，\n到商业化的距离。',
              '越过热度，追踪订单、交付与收入的真实进展。',
              '机器人产业哪些公司真正实现了商业化？比较收入来源、现金流与估值风险。',
              'industry',
              '技术 → 交付 → 实际收入',
            ],
            [
              ShieldCheck,
              '03',
              '估值与反证',
              '好的公司，\n也是好的价格？',
              '在不同情景中，检查安全边际与判断失效的条件。',
              '选择一家公司，分析其估值、安全边际与最重要的反面证据。',
              'value',
              '假设 → 情景 → 失效条件',
            ],
          ].map(([Icon, num, label, heading, body, prompt, cls, path]) => (
            <button key={cls} className={'perspective ' + cls} onClick={() => research(prompt)}>
              <div className="perspective-top">
                <span>
                  {num} / {label}
                </span>
                <ArrowUpRight size={18} />
              </div>
              <Icon className="method-icon" size={40} strokeWidth={1} />
              <h3>
                {heading.split('\n').map((s, i) => (
                  <React.Fragment key={i}>
                    {i > 0 && <br />}
                    {s}
                  </React.Fragment>
                ))}
              </h3>
              <p>{body}</p>
              <small>{path}</small>
            </button>
          ))}
        </div>
      </section>

      <section className="closing-statement reveal-section">
        <span className="section-kicker">03 / 保持独立，持续求证</span>
        <h2 className="tagline-reveal">
          {['不止一个结论，', '还有通往结论的路。'].map((line) => (
            <span key={line}>
              {Array.from(line).map((ch, i) => (
                <span className="reveal-word" key={i}>
                  {ch}
                </span>
              ))}
            </span>
          ))}
        </h2>
        <div className="closing-bottom">
          <p>
            发现线索，核验事实，保留反证。
            <br />
            把判断建立在可以回看的证据之上。
          </p>
          <button className="button" onClick={() => go('intelligence')}>
            探索前沿情报 <ArrowUpRight size={18} />
          </button>
        </div>
        <Compass className="closing-watermark" aria-hidden="true" strokeWidth={0.5} />
      </section>
    </div>
  )
}
