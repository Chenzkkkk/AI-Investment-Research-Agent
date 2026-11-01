import asyncio
from copy import deepcopy
import json
import pytest
from investment_agent.common import DataError
from investment_agent.config import Settings
from investment_agent.research_runtime import ResearchBudget,ACTIVE_BUDGET
from investment_agent.research_request import screening_constraints,normalize_topic
from investment_agent.sector_screen import rank_candidates
from investment_agent.ashare_research import model_packet


def test_interactive_usage_has_no_cumulative_cap_but_cancellation_works():
    b=ResearchBudget(unlimited_model_usage=True,max_model_calls=1,input_limit=1,output_limit=1)
    for _ in range(30):
        estimate,limit=b.reserve([{'content':'research'}],16384)
        b.record(estimate,{'prompt_tokens':100000,'completion_tokens':20000})
        assert limit==16384
    assert b.model_calls==30 and b.output_tokens==600000
    b.cancelled=lambda:True
    with pytest.raises(DataError,match='取消'):b.reserve([],100)


def test_scope_and_price_constraints_cannot_be_relaxed_by_planner():
    q='请调研股票价格10元以内，科技领域，非常有价值投资的公司'
    c=screening_constraints(q)
    assert c['price_max']==10 and c['price_max_inclusive']
    assert normalize_topic(q,'软件开发')=='科技'
    assert screening_constraints('股价低于10元')['price_max_inclusive'] is False
    from investment_agent.public_screen import sector_condition
    from investment_agent.sector_screen import candidates
    assert '通用设备' not in sector_condition('科技')
    accepted,rejected=candidates({'rows':[{'代码':'600000','名称':'机械公司','所属行业':'通用设备'}]},'科技')
    assert not accepted and rejected


def test_price_cap_is_hard_gate_with_date_and_real_quality_fields():
    assets=[];finances={}
    for code,price in [('600000.SH',10),('600001.SH',10.01),('600002.SH',9.2)]:
        assets.append({'code':code,'name':'科技公司','segment':'通信设备','screen_row':{
            '最新价(元) 2026-10-28':price,'成交额(元) 2026-10-28':1e8,'PE(TTM) 2026-10-28':15}})
        finances[code]={'periods':[{'period':'2026-09-30','published_at':'2026-10-27',
            'values':{'revenue':1e9,'profit_parent':1e8,'profit_ex_items':9e7,'operating_cashflow':1.1e8,'assets':2e9,'liabilities':1e9,'receivables':1e8,'inventory':1e8,'roe_pct':10},
            'derived':{'revenue_yoy_pct':10,'profit_ex_items_yoy_pct':15,'cashflow_to_parent_profit':1.1,'debt_to_assets_pct':50}}]}
    rows=rank_candidates(assets,finances,'2026-10-28','value',{'price_max':10,'price_max_inclusive':True})
    assert {r['code'] for r in rows if r['eligible']}=={'600000.SH','600002.SH'}
    assert any('不符合用户' in x for x in next(r for r in rows if r['code']=='600001.SH')['reasons'])


def test_role_context_omits_repeated_raw_rows_but_keeps_financial_facts():
    data={'symbol':'600000.SH','name':'科技公司','as_of':'2026-10-28','periods':[{
        'period':'2025-12-31','period_label':'2025年报','raw':{'oversized':'x'*200000},
        'values':{'revenue':1000,'profit_parent':100,'operating_cashflow':110},'derived':{},
        'source_tables':[{'url':'https://example.org/financials'}],'published_at':'2026-03-01'}]}
    packet={'cutoff':'2026-10-28','topic':'科技','universe':[{'code':'600000.SH','name':'科技公司'}],
        'sample_note':'真实数据测试结构','statuses':[],'evidence':[{'id':'E1','kind':'fundamental','subject':'科技公司','data':data,'source':'public','status':'available'}]}
    original=deepcopy(packet);text=model_packet(packet);view=json.loads(text)
    assert len(text)<10000 and packet==original
    assert view['evidence'][0]['data']['periods'][0]['values']['revenue']==1000
    assert view['evidence'][0]['data']['periods'][0]['data_source_url']=='https://example.org/financials'


def test_joint_conclusion_review_corrects_period_mismatch_with_real_evidence():
    from investment_agent.joint_review import review_conclusion
    packet={'cutoff':'2026-10-28','topic':'科技','universe':[],'sample_note':'测试','statuses':[],
        'evidence':[{'id':'E1','kind':'technical','subject':'测试公司','source':'synthetic-test','status':'available','data':{'note':'中报与三季报不可直接比较'}}]}
    class Client:
        async def complete(self,messages,**kwargs):
            assert kwargs['reasoning_effort']=='low' and not kwargs['allow_tools']
            return {'content':json.dumps({'summary':'已纠正期间不匹配。','reviewed_evidence':['E1'],
                'corrections':[{'original':'用中报解释三季报同比[E1]。','replacement':'中报与三季报期间不同，不能直接解释同比[E1]。','reason':'期间不匹配','evidence_ids':['E1']}]},ensure_ascii=False)},{}
    edited,review,usage=asyncio.run(review_conclusion(Settings(),packet,'用中报解释三季报同比[E1]。',Client()))
    assert '不能直接解释' in edited and review['corrections']


def test_joint_execution_updates_coverage_without_inventing_policy_verification():
    from investment_agent.professional_skills import CoverageChecklist
    trace=[{'id':'S1','tool':'joint_stock_research','result':{'ok':True,'data':{'status':'completed',
        'reports':{'fundamentals':'已完成','events':'已调查','bear':'已提出反证'},
        'coverage':[{'dimension':'fundamental','status':'available_partial_publication_verified'},{'dimension':'technical','status':'available'}],
        'source_statuses':[{'source':'cninfo','status':'available'},{'source':'official_disclosure','status':'body_retrieved'}]}}}]
    c=CoverageChecklist();c.observe(trace)
    assert c.items['financial']['status']=='calculated' and c.items['market']['status']=='calculated'
    assert c.items['valuation']['status']=='retrieved' and c.items['policy']['status']=='missing'


def test_interrupted_joint_research_resumes_evidence_instead_of_rescreening(tmp_path,monkeypatch):
    from investment_agent import ashare_research as research
    from investment_agent.sector_screen import PROFILES
    from types import SimpleNamespace
    folder=tmp_path/'data/ashare/runs/2026-10-28-12345678';folder.mkdir(parents=True)
    packet={'run_id':folder.name,'cutoff':'2026-10-28','question':'科技股价10元以内','topic':'科技',
        'screening':{'constraints':screening_constraints('科技股价10元以内')},'user_context':{'investment_profile':{'id':'value'}},'universe':[]}
    (folder/'packet.json').write_text(json.dumps(packet),encoding='utf-8')
    (folder/'result.json').write_text(json.dumps({'status':'partial','reports':{'review':'待校对'}}),encoding='utf-8')
    calls=[]
    async def analyze(settings,saved,progress):calls.append(saved['run_id']);return {'status':'completed'}
    monkeypatch.setattr(research,'analyze',analyze)
    result=asyncio.run(research.run_research(Settings(root=tmp_path),[],'2026-10-28',topic='科技',question=packet['question'],service=SimpleNamespace(calls=0)))
    assert result['resumed_from']==folder.name and calls==[folder.name]


def test_joint_reviewer_cannot_certify_failed_sources_and_repairs_format_once():
    from investment_agent.joint_review import review_conclusion
    packet={'cutoff':'2026-10-28','topic':'科技','universe':[],'sample_note':'测试','statuses':[],
        'evidence':[{'id':'E1','kind':'technical','subject':'公司','source':'test','status':'available','data':{}},
                    {'id':'E2','kind':'news','subject':'公司','source':'test','status':'unavailable','data':{'error':'offline'}}]}
    class Client:
        calls=0
        async def complete(self,messages,**kwargs):
            self.calls+=1;payload=json.loads(messages[-1]['content'])
            assert payload['allowed_evidence_ids']==['E1']
            assert [e['id'] for e in payload['context']['evidence']]==['E1']
            return {'content':json.dumps({'summary':'核对范围已明确。','reviewed_evidence':['E2' if self.calls==1 else 'E1'],'corrections':[]},ensure_ascii=False)},{}
    client=Client();text,review,_=asyncio.run(review_conclusion(Settings(),packet,'已取得资料[E1]。',client))
    assert client.calls==2 and review['reviewed_evidence']==['E1']


def test_financial_chart_income_fallback_keeps_accounting_basis_explicit():
    from investment_agent.report_data import financial_frame
    frame=financial_frame({'rows':[{'period':'2025-12-31','values':{'total_operating_income':1000,'profit_parent':100}},
        {'period':'2024-12-31','values':{'revenue':800,'total_operating_income':900,'profit_parent':80}}]})
    rows=frame.set_index('报告期')
    assert rows.loc['2025-12-31','收入']==1000 and rows.loc['2025-12-31','收入口径']=='营业总收入'
    assert rows.loc['2024-12-31','收入']==800 and rows.loc['2024-12-31','收入口径']=='营业收入'
