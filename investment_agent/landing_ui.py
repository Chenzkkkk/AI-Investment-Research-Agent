"""Research desk home. All figures and links are read from the existing report catalog."""
from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo
import streamlit as st
from .report_data import catalog
from .visual_theme import icon


def navigate(page):
    st.session_state['workspace']=page
    st.session_state['advanced_workspace']='不打开'


def begin_question(question=''):
    if question.strip():
        st.session_state['research_draft']=question.strip()
    navigate('研究对话')


def _report_row(record):
    category='公司与投资' if record['category']=='ashare' else '前沿情报'
    status='研究草稿' if record.get('status')=='partial' else '已归档'
    date=str(record.get('date') or '')[:10] or '日期未记录'
    href='?'+record['kind']+'='+record['id']
    display_title=record['title'].split('用户自述投资约束',1)[0].strip()
    return (f'<a class="zh-report-row" href="{escape(href,quote=True)}" target="_self">'
            f'<div><div class="zh-report-title">{escape(display_title)}</div>'
            f'<div class="zh-report-summary">{escape(record["summary"])}</div>'
            f'<div class="zh-report-meta"><span>{category}</span><time>{escape(date)}</time>'
            f'<span class="zh-status">{status}</span></div></div>{icon("arrow")}</a>')


def render(settings):
    records=catalog(settings.root)
    count=len(records)
    companies=sum(r['category']=='ashare' for r in records)
    intelligence=sum(r['category']=='intelligence' for r in records)
    latest=str(records[0].get('date') or '')[:10] if records else '—'
    now=datetime.now(ZoneInfo('Asia/Shanghai'))
    weekdays='一二三四五六日'
    st.html('<div class="zh-topline"><div class="zh-context">研究空间 / 工作台</div>'
            f'<time>{now:%Y年%m月%d日} · 星期{weekdays[now.weekday()]}</time></div>'
            '<div class="zh-desk-title"><h1>让每一个判断，有据可循。</h1><span>知衡 · 投资研究工作台</span></div>'
            '<p class="zh-intro">从行业线索到公司价值，把问题、数据与反面证据放在同一张研究桌上。</p>')
    with st.container(key='home-compose'):
        st.html('<div class="zh-question-label">'+icon('spark')+'今天，想研究什么？</div>')
        question,action=st.columns([5,1.35],vertical_alignment='bottom')
        with question:
            draft=st.text_input('研究问题',placeholder='输入一家公司、一个行业，或一个值得验证的判断…',
                               label_visibility='collapsed',key='home-question')
        with action:
            st.button('进入研究对话 →',type='primary',width='stretch',on_click=begin_question,args=(draft,))
        st.html('<p class="zh-query-hint">公司基本面 · 产业商业化 · 财务质量 · 估值与风险</p>')

    st.html('<div class="zh-stats">'
            f'<div class="zh-stat"><span>研究档案</span><strong>{count:,}</strong><small>份报告</small></div>'
            f'<div class="zh-stat"><span>公司与投资研究</span><strong>{companies:,}</strong><small>份</small></div>'
            f'<div class="zh-stat"><span>前沿情报研究</span><strong>{intelligence:,}</strong><small>份</small></div>'
            f'<div class="zh-stat"><span>最近归档</span><strong style="font-size:20px">{escape(latest or "—")}</strong></div></div>')

    left,right=st.columns([2,1],gap='large')
    with left,st.container(key='home-recent'):
        st.html('<div class="zh-panel-header"><h2>最近的研究</h2><small>来自本机研究档案</small></div>')
        if records:
            st.html(''.join(_report_row(r) for r in records[:3]))
        else:
            st.html('<div class="zh-empty">你的第一份研究会保存在这里。输入一个问题，开始建立可追溯的研究档案。</div>')
        st.button('查看全部研究报告 →',width='stretch',on_click=navigate,args=('报告库',),key='home-all-reports')

    with right,st.container(key='home-path'):
        st.html('<div class="zh-panel-header"><h2>研究，从线索走向判断</h2></div>'
                '<div class="zh-method"><h3>结论之外，还要看证据。</h3>'
                '<p>研究过程保留来源、口径和未知因素，让下一次复核有迹可循。</p>'
                '<div class="zh-evidence-step"><b>发现线索</b><span>政策、技术与商业化，区分事实和观点。</span></div>'
                '<div class="zh-evidence-step"><b>交叉核验</b><span>财报、公告与行情，回到原始材料。</span></div>'
                '<div class="zh-evidence-step"><b>形成判断</b><span>记录估值情景、反面证据与失效条件。</span></div>'
                '<div class="zh-method-note">每份报告保留研究时点。历史快照以原始日期与来源为准。</div></div>')
        st.button('浏览前沿情报 →',width='stretch',on_click=navigate,args=('前沿情报',))
        st.button('探索研究示例  ↗',width='stretch',on_click=navigate,args=('研究看板',))

    st.html('<div class="zh-panel-header"><h2>换个角度，提出好问题</h2><small>选择后可编辑，不会立即发起研究</small></div>')
    prompts=[('公司质量','这家公司的利润，真的变成了现金吗？','分析工业富联的财务质量，重点核对经营现金流、应收账款和资本开支。'),
             ('产业进展','机器人商业化，走到哪一步了？','机器人产业哪些公司真正实现了商业化？比较收入来源、现金流与估值风险。'),
             ('前沿情报','哪些新进展，值得重新审视？','最近 AI Agent 商业化有哪些有原文依据的新进展？请区分事实与推断。')]
    for col,(label,title,prompt) in zip(st.columns(3),prompts):
        with col:
            st.html(f'<div class="zh-starter"><small>{label}</small><p>{title}</p></div>')
            st.button('带着这个问题研究 ↗',key='home-prompt-'+label,width='stretch',on_click=begin_question,args=(prompt,))
    st.html('<footer class="zh-footer"><b>知衡 · 让研究沉淀为判断</b>'
            '<span>本地研究与归档 · 结论需结合适用条件，研究判断不代表收益承诺</span></footer>')
