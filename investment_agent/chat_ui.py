"""Clean conversation workspace: only the current question and progress are shown."""
import json
import streamlit as st
from .visual_theme import hero
from .common import DataError,safe
from .research_jobs import ResearchJobs, resume_job
from .sector_screen import PROFILES


@st.cache_resource
def jobs(root): return ResearchJobs(root)


STATUS={'checked':'已核查','calculated':'已计算，待复核假设','retrieved':'已取得材料，待核查','conflict':'存在矛盾','missing':'已执行但数据不足','not_applicable':'不适用','not_run':'尚未执行'}
MODES={'auto':'自动识别研究类型','ashare':'A 股投资分析','intelligence':'前沿情报分析'}
PROMPTS={
    'auto':['机器人产业哪些公司真正实现了商业化？比较现金流、估值与风险。','分析工业富联的财务质量，并告诉我最需要进一步核实的因素。','最近有哪些可能改变产业竞争格局的新产品？'],
    'ashare':['请对 600887.SH 做完整的 1—3 年价值投资分析，包含财务质量、估值、安全边际与风险。','筛选机器人产业中商业化已有收入的 A 股公司，并比较现金流和估值。','分析 601138.SH 的财务质量、业务分部、股东变化与关键公告。'],
    'intelligence':['最近 AI Agent 商业化有哪些有原文依据的新进展？','最近机器人产品发布与真实交付有什么变化？请区分事实和推断。','整理最近前沿科技政策、产品与融资变化，并给出后续观察指标。'],
}


def render(settings):
    runner=jobs(str(settings.root)); store=runner.store
    cid=st.session_state.get('research_conversation')
    if not cid:
        cid=store.create_conversation(); st.session_state.research_conversation=cid
    task=store.latest(cid); active=bool(task and task['status'] in ('queued','running'))
    profile=store.setting('investment_profile',{'style':'value','mode':'auto','constraints':{}})

    heading,action=st.columns([5,1])
    with heading:
        hero('研究对话','围绕一个问题，追踪数据、证据与判断。完整报告自动归档。','研究空间 / 研究对话')
    with action:
        if st.button('＋ 新研究',width='stretch',disabled=active):
            st.session_state.research_conversation=store.create_conversation(); st.rerun()

    controls=st.columns([3,3,2])
    with controls[0]:
        mode=st.selectbox('研究类型',list(MODES),index=list(MODES).index(profile.get('mode','auto')),
            format_func=lambda k:MODES[k],key='chat_research_mode',
            help='自动识别会按问题选择工具；也可明确指定 A 股或前沿情报研究流程。')
    with controls[1]:
        settings.investment_style=st.selectbox('本轮投资偏好',list(PROFILES),index=list(PROFILES).index(profile.get('style','value')),
            format_func=lambda k:PROFILES[k]['label']+' · '+PROFILES[k]['horizon'],key='chat_style',
            disabled=mode=='intelligence')
    with controls[2]:
        show_evidence=st.toggle('显示研究侧栏',value=True)
    constraints=profile.get('constraints',{})
    if mode!='intelligence':
        with st.expander('我的投资约束（可选）'):
            horizon=st.text_input('投资期限',value=constraints.get('horizon',''))
            risk=st.selectbox('风险承受',['未提供','较低','中等','较高'],index=['未提供','较低','中等','较高'].index(constraints.get('risk') if constraints.get('risk') in ['较低','中等','较高'] else '未提供'))
            liquidity=st.text_input('流动性需要与已有持仓',value=constraints.get('liquidity',''),help='仅保存在本机；发起研究时作为用户约束传给已配置模型。')
            constraints={'horizon':horizon,'risk':risk,'liquidity':liquidity}
    profile={'style':settings.investment_style,'mode':mode,'constraints':constraints,'reasoning_effort':settings.reasoning_effort}
    from .research_jobs import SOURCES
    profile.update(model=settings.model, sources={key:getattr(settings,field) for key,field in SOURCES.items()})
    profile=safe(profile,settings.secrets)

    with st.container(key='research-columns'):
        main,aside=st.columns([7,3]) if show_evidence else (st.container(),None)
    question=None
    with main:
        if st.session_state.get('research_draft') and not active:
            with st.container(border=True):
                draft=st.text_area('准备研究的问题',value=st.session_state['research_draft'],key='home-research-draft',height=105)
                if st.button('开始这项研究 →',type='primary',width='stretch',disabled=not draft.strip()):
                    question=draft.strip()
                    st.session_state.pop('research_draft',None)
        if not active:
            if not task and not st.session_state.get('research_draft'):
                st.html('<div class="zh-chat-intro"><h2>把想法，变成值得验证的问题。</h2><p>研究一家公司的现金流、比较一个产业的商业化进展，<br>或检验一个关于未来的判断。</p></div>')
            with st.container(border=True):
                st.caption('研究模板 · 可选')
                template=st.selectbox('选择一个问题模板',['自定义问题']+PROMPTS[mode],key='chat-template-'+mode,label_visibility='collapsed')
                if st.button('使用模板开始研究 →',disabled=template=='自定义问题',width='stretch'):
                    question=template
        if task and active:
            st.caption('当前问题：'+task['question'])
        elif task and task['status'] in ('completed','partial'):
            result=json.loads(task.get('result') or '{}')
            st.success('本轮研究已保存。对话区不保留历史卡片，可打开当前报告或开始新研究。')
            st.caption(str(result.get('created_at',''))+' · 推理 '+result.get('reasoning_effort',settings.reasoning_effort)+' · 已归档到「我的报告」')
            if st.button('打开当前完整报告 →',key='open-current-'+task['id'],type='primary',width='stretch'):
                from .report_workspace import open_report
                open_report(result); st.rerun()
        question=st.chat_input('问一个行业、一家公司，或一个关于未来的判断…',disabled=active) or question
        if task:
            @st.fragment(run_every='2s' if active else None)
            def task_status():
                current=store.task(task['id'])
                if active and current['status'] not in ('queued','running'): st.rerun()
                if current['status'] in ('queued','running'):
                    st.info('研究中 · '+current['progress'])
                    st.caption('可以关闭浏览器；本地网页服务运行时会继续。服务重启后可从证据继续。')
                    if st.button('停止后续研究',key='cancel-'+task['id']): store.cancel(task['id']); st.rerun()
                elif current['status'] in ('failed','interrupted','cancelled','partial'):
                    st.warning('部分完成：可在剩余预算内继续已保存的证据与报告。' if current['status']=='partial' else current['progress'])
                    if st.button('从已保存进度继续',key='resume-'+task['id']):
                        try:
                            resume_job(runner,settings,task['id'])
                            st.rerun()
                        except DataError as exc:
                            st.warning(str(exc))
            task_status()
    if aside is not None:
        with aside:
            with st.container(key='research-evidence'):
                st.markdown('#### 研究依据')
                st.caption('专业方法固定计算，Agent 根据研究类型选择调查路径。')
                st.html('<div class="zh-method"><div class="zh-evidence-step"><b>前沿情报</b><span>政策、技术、产品与商业化</span></div><div class="zh-evidence-step"><b>公司研究</b><span>商业模式、三表与治理</span></div><div class="zh-evidence-step"><b>估值与风险</b><span>情景、反证与失效条件</span></div></div>')
                result=json.loads(task.get('result') or '{}') if task and task.get('result') else {}
                unknown=result.get('research_coverage',{}).get('important_unknowns',[])
                if unknown:
                    st.markdown('#### 仍需关注')
                    for item in unknown: st.caption('• '+item['label']+'：'+STATUS.get(item['status'],''))
                with st.expander('专业能力目录'):
                    from .professional_skills import catalog
                    for spec in catalog(): st.caption(spec['title']+' · '+('证据调查' if spec['kind']=='workflow' else '计算/数据'))
    if st.session_state.get('intel_transfer'):
        st.info('来自前沿情报：'+st.session_state.intel_transfer)
        if st.button('研究这条消息',disabled=active): question=st.session_state.pop('intel_transfer')
    if question:
        store.set_setting('investment_profile',profile)
        tid=store.create_task(cid,safe(question,settings.secrets),profile)
        runner.start(tid,settings)
        st.rerun()
