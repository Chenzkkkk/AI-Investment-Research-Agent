"""Small, deterministic planning and evidence checks around the existing engine.

No network, model calls, trades or automatic claim-veracity scores.
"""
import json
import re
from datetime import date
from .common import DataError, now

VERSION = '1.0.0'


def plan(question):
    methods = []
    if re.search(r'市场规模|TAM|SAM|SOM|渗透率|market siz', question, re.I): methods.append('market-sizing')
    if re.search(r'科技|AI|人工智能|算力|半导体|机器人|技术|商业化|假设|反证', question, re.I): methods.extend(['filing-business-evidence','research-hypotheses'])
    if methods or re.search(r'深度|完整|研究|估值', question): methods.append('evidence-audit')
    return {'version': VERSION, 'suggested_skills': methods,
            'stages': ['界定标的与截止日', '取得证据并记录缺口', '按需计算与检验反面解释', '复核引用与未知因素'],
            'stop_conditions': ['权限或额度失败后停止重复请求该来源', '不为填满工具清单调用无关工具', '缺少证据时保留未知，不补造结果']}


def guidance(contract):
    return ('\n本轮执行契约（调度提示，不是证据）：'+json.dumps(contract, ensure_ascii=False)+
            '\n相关新方法可通过 professional_method 读取；只在有相应输入时 execute_professional_skill。'
            'market-sizing 需有依据的市场边界和情景输入，不能把示例数字用于实际研究。'
            'research-hypotheses 用于竞争解释与可观察反证。evidence-audit 只验证声明和引用结构，不证明事实为真。')


def evidence_audit(inputs):
    sources, claims = inputs.get('sources', []), inputs.get('claims', [])
    if not isinstance(sources, list) or not isinstance(claims, list) or len(sources)>100 or len(claims)>100:
        raise DataError('AUDIT_INPUT', 'sources 和 claims 必须为最多100条的数组。')
    if any(not isinstance(x, dict) for x in sources+claims): raise DataError('AUDIT_INPUT', '每项须为对象。')
    ids = [s.get('id') for s in sources]
    if any(not isinstance(x,str) or not x for x in ids) or len(ids)!=len(set(ids)):
        raise DataError('AUDIT_SOURCE_ID', '来源编号须非空且唯一。')
    by_id = {s['id']:s for s in sources}; issues=[]
    if not claims: issues.append({'claim':None,'code':'no_claims'})
    cutoff = inputs.get('as_of') or now()[:10]
    try: date.fromisoformat(cutoff)
    except (ValueError, TypeError): raise DataError('AUDIT_DATE','截止日期须为YYYY-MM-DD。') from None
    for i,c in enumerate(claims):
        ref=c.get('refs',[]); kind=c.get('type'); cid=c.get('id',str(i+1))
        if kind not in ('fact','inference','scenario','opinion'): issues.append({'claim':cid,'code':'missing_claim_type'})
        if not isinstance(c.get('text'),str) or not c['text'].strip(): issues.append({'claim':cid,'code':'empty_claim'})
        if not isinstance(ref,list) or any(not isinstance(x,str) for x in ref):
            issues.append({'claim':cid,'code':'invalid_refs'});continue
        if not ref or any(r not in by_id for r in ref): issues.append({'claim':cid,'code':'missing_or_unknown_source'})
        if kind in ('inference','scenario') and not c.get('conditions'): issues.append({'claim':cid,'code':'missing_conditions'})
        for r in ref:
            source=by_id.get(r)
            if not source:continue
            if not re.match(r'^https?://[^\s]+$',str(source.get('url',''))): issues.append({'claim':cid,'source':r,'code':'missing_url'})
            stamp=source.get('published','')
            try: source_date=date.fromisoformat(stamp[:10])
            except (ValueError,TypeError): issues.append({'claim':cid,'source':r,'code':'unknown_publication_date'});continue
            if source_date>date.fromisoformat(cutoff): issues.append({'claim':cid,'source':r,'code':'future_evidence'})
    return {'structurally_valid':not issues,'claim_count':len(claims),'source_count':len(sources),'issues':issues,
            'scope':'结构检查，不验证来源真实性、原文支持程度或投资结论；须人工及原文复核。'}


def audit_execution(trace, contract):
    executed=[];failures=[];duplicates=[];seen=set()
    for entry in trace:
        name=entry.get('tool','unknown');args=entry.get('arguments',{});result=entry.get('result',{})
        label=args.get('name',name) if name=='execute_professional_skill' else name
        executed.append(label)
        if result.get('ok') is False:
            error=result.get('error',{});code=error.get('code','unknown') if isinstance(error,dict) else 'unknown'
            key=json.dumps([name,args],sort_keys=True,ensure_ascii=False,default=str)
            if key in seen:duplicates.append(label)
            seen.add(key);failures.append({'tool':label,'code':code,'evidence_id':entry.get('id')})
    return {'version':VERSION,'planned_skills':contract['suggested_skills'],'executed_tools':list(dict.fromkeys(executed)),
            'tool_calls':len(trace),'failed_calls':failures,'repeated_failed_requests':duplicates,
            'scope':'执行记录审计；未调用的建议技能不自动判失败，成功调用不等于事实已核实。'}
