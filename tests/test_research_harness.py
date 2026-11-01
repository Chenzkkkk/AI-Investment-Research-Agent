import json
import pytest
from investment_agent.research_harness import plan,evidence_audit,audit_execution
from investment_agent.common import DataError
from investment_agent.professional_skills import method,execute,REGISTRY


def test_task_routing_is_bounded_and_not_a_tool_checklist():
    assert plan('601138行情')['suggested_skills']==[]
    assert plan('AI市场规模与商业化')['suggested_skills']==['market-sizing','filing-business-evidence','research-hypotheses','evidence-audit']
    report=audit_execution([],plan('深度研究'))
    assert report['tool_calls']==0 and report['planned_skills']==['evidence-audit']


def test_filing_excerpts_are_bounded_and_absence_stays_empty():
    from investment_agent.filing_business import excerpts
    assert excerpts('仅有资产负债表',['订单'])==[]
    text='\n\n'.join('AI出货增长，公司自述。'+str(i)*800 for i in range(20))
    result=excerpts(text,['AI'],limit=3)
    assert len(result)==3 and all(len(x['text'])<=770 for x in result)


def test_audit_rejects_false_citation_and_future_evidence():
    result=evidence_audit({'as_of':'2026-10-31','sources':[{'id':'A','url':'https://example.com','published':'2026-11-01'}],
        'claims':[{'id':'C','text':'推断','type':'inference','refs':['A','B']}]})
    assert not result['structurally_valid']
    assert {r['code'] for r in result['issues']}=={'future_evidence','missing_or_unknown_source','missing_conditions'}
    with pytest.raises(DataError):evidence_audit({'sources':[{'id':'A'},{'id':'A'}]})
    assert not evidence_audit({})['structurally_valid']


def test_failed_repeat_audit_does_not_count_success_as_failure():
    entries=[{'id':'S1','tool':'stock_data','arguments':{'code':'601138'},'result':{'ok':False,'error':{'code':'QUOTA'}}}]
    report=audit_execution(entries*2,plan('股票'))
    assert report['repeated_failed_requests']==['stock_data']
    assert report['failed_calls'][0]['code']=='QUOTA'


@pytest.mark.anyio
async def test_missing_provider_configuration_blocks_other_operations(tmp_path):
    from investment_agent.service import DataService
    from investment_agent.config import Settings
    service=DataService(Settings(root=tmp_path,enable_ifind=True))
    calls=[]
    async def unavailable():
        calls.append(1)
        raise DataError('IFIND_CONFIGURATION','configuration missing')
    first=await service.fetch('ifind',{'operation':'quote'},unavailable)
    second=await service.fetch('ifind',{'operation':'statements'},unavailable)
    assert not first.ok and second.error['code']=='SOURCE_BLOCKED' and len(calls)==1


@pytest.mark.anyio
async def test_market_sizing_executes_upstream_math_and_rejects_double_count():
    assert {'market-sizing','filing-business-evidence','research-hypotheses','evidence-audit'}<=REGISTRY.keys()
    sample=method('market-sizing')['input_example']
    result=await execute(None,'market-sizing',sample)
    assert result['ok'] and result['data']['assumptions']['source_truth_verified'] is False
    duplicate=json.loads(json.dumps(sample))
    duplicate['top_down']['components'][1]['coverage_key']=duplicate['top_down']['components'][0]['coverage_key']
    with pytest.raises(DataError):await execute(None,'market-sizing',duplicate)


@pytest.fixture
def anyio_backend():
    return "asyncio"
