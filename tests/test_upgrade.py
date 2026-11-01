import asyncio
from types import SimpleNamespace

import pytest

from investment_agent.common import DataError
from investment_agent.config import Settings
from investment_agent.ifind import IFindProvider
from investment_agent.intelligence.analytics import analytics_frames
from investment_agent.report_data import research_category


def test_ifind_disabled_never_calls_client(tmp_path):
    def forbidden():
        pytest.fail('disabled source must not create a client')
    provider=IFindProvider(Settings(root=tmp_path,enable_ifind=False),client_factory=forbidden)
    with pytest.raises(DataError) as error:
        asyncio.run(provider.request('quote','600519'))
    assert error.value.code=='DISABLED'


def test_ifind_unconfigured_gateway_has_clear_safe_error(tmp_path,monkeypatch):
    import sys
    def unavailable(**kwargs):raise ValueError('missing key synthetic-private')
    monkeypatch.setitem(sys.modules,'agent_gw',SimpleNamespace(AgentGwClient=unavailable))
    with pytest.raises(DataError) as caught:
        IFindProvider(Settings(root=tmp_path,enable_ifind=True))._client()
    assert caught.value.code=='IFIND_CONFIGURATION' and 'synthetic-private' not in str(caught.value)


def test_ifind_response_is_bounded_and_saved_under_workspace(tmp_path):
    calls=[]
    class Tools:
        def call_data_source_tool(self,payload):
            calls.append(payload)
            return SimpleNamespace(raw={'is_success':True,'result':{'assistant':['测试返回']},
                'files':[{'name':'../../unsafe.csv','content':'ticker,ROE\n600519.SH,0.31\n'}]})
    class Client:
        tools=Tools()
        def __enter__(self): return self
        def __exit__(self,*args): pass
    provider=IFindProvider(Settings(root=tmp_path,enable_ifind=True),client_factory=Client)
    result=asyncio.run(provider.request('financial_index','600519',report_date='2025-12-31',category='profitability'))
    assert result.ok and result.data['rows'][0]['ticker']=='600519.SH'
    assert calls[0]['api_name']=='ifind_get_stock_financial_index'
    assert calls[0]['params']['financial_parameter']=='2025-12-31'
    saved=list((tmp_path/'data/ifind').glob('*.csv'))
    assert len(saved)==1 and 'unsafe' not in str(saved[0])


def test_report_classification_uses_saved_type_and_evidence():
    assert research_category({'research_type':'intelligence'})=='intelligence'
    assert research_category({'trace':[{'tool':'ifind_research'}]})=='ashare'
    assert research_category({'trace':[{'tool':'search_intelligence'}]})=='intelligence'
    assert research_category({'kind':'research','question':'机器人行业筛选'})=='ashare'


def test_intelligence_analytics_separates_coverage_topics_and_sources():
    rows=[{'id':'e1','published':'2026-10-27T10:00:00+08:00','domain':'人工智能','region':'全球',
           'analysis':{'topics':['Agent'],'impacts':[{}],'conflicts':[],'unknowns':['x']}},
          {'id':'e2','published':'2026-10-28T10:00:00+08:00','domain':'人工智能','region':'中国','analysis':None}]
    articles=[{'event_id':'e1','domain':'人工智能','tier':'原始发布','coverage':'正文已提取','url':'https://example.com/a'}]
    frames=analytics_frames(rows,articles)
    assert len(frames['trend'])==2
    assert frames['topics'].iloc[0]['主题']=='Agent'
    assert frames['sources'].iloc[0]['来源站点']=='example.com'
    assert set(frames['readiness']['整理状态'])=={'已完成中文整理','待整理'}
