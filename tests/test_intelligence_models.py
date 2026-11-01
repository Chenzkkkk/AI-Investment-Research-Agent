import json
import httpx
import pytest
from unittest.mock import patch
from investment_agent.config import Settings
from investment_agent.intelligence.model_client import OpenAIIntelligenceClient,configuration,make_client
from investment_agent.common import DataError
from investment_agent.research_runtime import ResearchBudget,ACTIVE_BUDGET


def test_existing_key_never_implicitly_switches_provider(tmp_path,monkeypatch):
    monkeypatch.delenv('INTELLIGENCE_PROVIDER',raising=False)
    (tmp_path/'.env').write_text('OPENAI_API_KEY=test-key\n',encoding='utf-8')
    assert configuration(tmp_path)['provider']=='deepseek'
    assert type(make_client(Settings(root=tmp_path))).__name__=='DeepSeekClient'


@pytest.mark.anyio
async def test_responses_usage_and_no_secret_error_reflection(tmp_path):
    cfg=Settings(root=tmp_path)
    client=OpenAIIntelligenceClient(cfg,{'key':'secret-test-key','model':'test-model'})
    budget=ResearchBudget();token=ACTIVE_BUDGET.set(budget)
    captured=[]
    async def post(self,url,**kw):
        captured.append(kw['json'])
        return httpx.Response(200,json={'status':'completed','model':'test-model','usage':{'input_tokens':11,'output_tokens':7},
            'output':[{'type':'message','content':[{'type':'output_text','text':'正文'}]}]})
    try:
        with patch.object(httpx.AsyncClient,'post',post):
            msg,usage=await client.complete([{'role':'user','content':'材料'}])
        assert msg['content']=='正文' and budget.input_tokens==11 and budget.output_tokens==7
        assert captured[0]['store'] is False and 'secret-test-key' not in json.dumps(captured)
        async def denied(*args,**kwargs):return httpx.Response(429,json={'error':{'message':'secret-test-key'}})
        with patch.object(httpx.AsyncClient,'post',denied):
            with pytest.raises(DataError) as error:await client.complete([])
        assert error.value.code=='OPENAI_HTTP_429' and 'secret-test-key' not in str(error.value)
    finally:ACTIVE_BUDGET.reset(token)


@pytest.mark.anyio
async def test_incomplete_response_is_not_a_finished_report(tmp_path):
    client=OpenAIIntelligenceClient(Settings(root=tmp_path),{'key':'test','model':'test'})
    async def incomplete(*a,**k):return httpx.Response(200,json={'status':'incomplete','usage':{},'output':[]})
    with patch.object(httpx.AsyncClient,'post',incomplete):
        with pytest.raises(DataError) as error:await client.complete([])
    assert error.value.code=='OPENAI_INCOMPLETE'


@pytest.fixture
def anyio_backend():
    return "asyncio"
