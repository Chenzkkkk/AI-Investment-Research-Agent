"""Local-only analytical views over saved intelligence evidence."""
from collections import Counter
from urllib.parse import urlsplit

import pandas as pd
import plotly.express as px
import streamlit as st

from ..dashboard_charts import style, COLORS
from ..visual_theme import section


def analytics_frames(rows, articles):
    ids={r['id'] for r in rows}
    events=pd.DataFrame([{
        '日期':(r.get('published') or '')[:10], '领域':r.get('domain') or '未分类',
        '地区':r.get('region') or '未知', '已整理':bool(r.get('analysis')),
        '主题':(r.get('analysis') or {}).get('topics',[]),
        '影响数':len((r.get('analysis') or {}).get('impacts',[])),
        '冲突数':len((r.get('analysis') or {}).get('conflicts',[])),
        '未知数':len((r.get('analysis') or {}).get('unknowns',[])),
    } for r in rows])
    materials=pd.DataFrame([{
        'event_id':a['event_id'], '领域':a.get('domain') or '未分类',
        '证据类型':a.get('tier') or '未标注', '正文覆盖':a.get('coverage') or '未标注',
        '来源站点':urlsplit(a.get('url') or '').hostname or '未知站点',
    } for a in articles if a.get('event_id') in ids])
    frames={'events':events,'materials':materials}
    if not events.empty:
        dated=events[events['日期'].str.len()==10].copy()
        dated['日期']=pd.to_datetime(dated['日期'],errors='coerce')
        dated=dated.dropna(subset=['日期'])
        frames['trend']=dated.groupby(['日期','领域'],as_index=False).size().rename(columns={'size':'收录事件数'})
        frames['domains']=events.groupby('领域',as_index=False).size().rename(columns={'size':'事件数'}).sort_values('事件数')
        topics=Counter(t for values in events['主题'] for t in values if isinstance(t,str) and t.strip())
        frames['topics']=pd.DataFrame([{'主题':k,'涉及事件数':v} for k,v in topics.most_common(12)]).sort_values('涉及事件数') if topics else pd.DataFrame()
        frames['readiness']=events.groupby('已整理',as_index=False).size().rename(columns={'size':'事件数'})
        frames['readiness']['整理状态']=frames['readiness']['已整理'].map({True:'已完成中文整理',False:'待整理'})
        frames['research']=events.groupby('领域',as_index=False)[['影响数','冲突数','未知数']].sum()
    if not materials.empty:
        frames['sources']=materials.groupby('来源站点',as_index=False).size().rename(columns={'size':'材料数'}).sort_values('材料数').tail(12)
        frames['tiers']=materials.groupby(['领域','证据类型'],as_index=False).size().rename(columns={'size':'材料数'})
    return frames


def render_analytics(rows, store):
    section('情报分析看板','LOCAL EVIDENCE / NOT GLOBAL HEAT','chart')
    st.caption('所有图表仅描述当前筛选下的本机收录材料。采集覆盖变化会影响数量，不代表全网热度或投资收益。')
    frames=analytics_frames(rows,store.article_coverage())
    events=frames['events']
    if events.empty:
        st.info('当前筛选下暂无可分析事件。'); return
    materials=frames['materials']
    a,b,c,d=st.columns(4)
    a.metric('筛选事件',len(events))
    b.metric('中文整理率',f"{events['已整理'].mean():.0%}")
    c.metric('材料 / 来源站点',f"{len(materials)} / {materials['来源站点'].nunique() if not materials.empty else 0}")
    d.metric('含证据冲突事件',int((events['冲突数']>0).sum()))

    if not frames.get('trend',pd.DataFrame()).empty:
        fig=px.bar(frames['trend'],x='日期',y='收录事件数',color='领域',color_discrete_sequence=COLORS)
        st.plotly_chart(style(fig,350),width='stretch',key='intel-analytics-trend',config={'displayModeBar':False})
        st.caption('按公开日期统计；待核实时间的材料不进入趋势图。')
    left,right=st.columns(2)
    with left:
        section('领域结构',symbol='layers')
        fig=px.pie(frames['domains'],names='领域',values='事件数',hole=.58,color_discrete_sequence=COLORS)
        fig.update_traces(textposition='inside',textinfo='percent+label')
        st.plotly_chart(style(fig,340),width='stretch',key='intel-analytics-domains',config={'displayModeBar':False})
    with right:
        section('整理进度',symbol='check')
        fig=px.bar(frames['readiness'],x='整理状态',y='事件数',color='整理状态',
                   color_discrete_map={'已完成中文整理':'#59d6d0','待整理':'#e8b96b'})
        st.plotly_chart(style(fig,340),width='stretch',key='intel-analytics-readiness',config={'displayModeBar':False})

    left,right=st.columns(2)
    with left:
        section('主题集中度','TOPICS IN SAVED ANALYSIS','focus')
        if not frames.get('topics',pd.DataFrame()).empty:
            fig=px.bar(frames['topics'],x='涉及事件数',y='主题',orientation='h',color_discrete_sequence=['#72a7ff'])
            st.plotly_chart(style(fig,390),width='stretch',key='intel-analytics-topics',config={'displayModeBar':False})
        else: st.info('已整理事件中暂无主题标签。')
    with right:
        section('来源材料分布','PUBLISHER HOSTS','radar')
        if not frames.get('sources',pd.DataFrame()).empty:
            fig=px.bar(frames['sources'],x='材料数',y='来源站点',orientation='h',color_discrete_sequence=['#59d6d0'])
            st.plotly_chart(style(fig,390),width='stretch',key='intel-analytics-sources',config={'displayModeBar':False})
        else: st.info('当前事件暂无来源材料。')
        st.caption('不同站点不等于独立验证；同一事件的转载仍须核对。')

    if not frames.get('tiers',pd.DataFrame()).empty:
        section('领域 × 证据类型','EVIDENCE MATRIX','layers')
        matrix=frames['tiers'].pivot(index='领域',columns='证据类型',values='材料数').fillna(0)
        fig=px.imshow(matrix,text_auto=True,aspect='auto',color_continuous_scale=['#111c2c','#28506a','#59d6d0'])
        st.plotly_chart(style(fig,360),width='stretch',key='intel-analytics-tiers',config={'displayModeBar':False})
        st.caption('用于发现某领域是否过度依赖社区线索或项目自述；数量不表示证据质量已经通过核验。')

    section('推断与待核验事项','MODEL ANALYSIS / UNKNOWNS','pulse')
    research=frames['research'].melt(id_vars='领域',value_vars=['影响数','冲突数','未知数'],var_name='项目',value_name='条目数')
    fig=px.bar(research,x='领域',y='条目数',color='项目',barmode='group',
               color_discrete_map={'影响数':'#72a7ff','冲突数':'#f18ca9','未知数':'#e8b96b'})
    st.plotly_chart(style(fig,360),width='stretch',key='intel-analytics-research',config={'displayModeBar':False})
    st.caption('影响条目是模型推断，冲突与未知项用于安排后续核查，不应解读为利好或利空评分。')
