"""Opt-in live technology acceptance. Writes local results, never prints credentials."""
import argparse
import asyncio
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from investment_agent.config import Settings
from investment_agent.agent import ResearchAgent,DeepSeekClient
from investment_agent.service import DataService
from investment_agent.intelligence.model_client import OpenAIIntelligenceClient,configuration
from investment_agent.intelligence.research_agent import IntelligenceResearchAgent
from investment_agent.common import safe,now


async def main():
    settings=replace(Settings.load(),max_calls=80,max_rounds=8,max_output_tokens=12288)
    directory=ROOT/'data/technology-acceptance';directory.mkdir(parents=True,exist_ok=True)
    summary={'checked_at':now(),'sources':[],'research':{},'models':{}}
    service=DataService(settings)
    for source in ('public','ifind','miaoxiang','choice'):
        if not service.enabled(source):
            summary['sources'].append({'source':source,'status':'disabled'});continue
        try:
            response=await asyncio.wait_for(service.stock('601138.SH',source=source),timeout=65)
            summary['sources'].append({'source':source,'ok':response.ok,'error':response.error,'data_time':response.data_time})
        except Exception as exc:summary['sources'].append({'source':source,'error':getattr(exc,'code',type(exc).__name__)})
        print('source',source,summary['sources'][-1].get('ok',summary['sources'][-1].get('error')),flush=True)
    agent=ResearchAgent(settings,service=service)
    question='以工业富联（601138.SH）为例做科技行业深度研究：核验AI服务器商业化与最新财务、现金流和行情，分析估值与客户集中风险。按证据需要调用专业技能，给出竞争解释、反证和待观察事项。注明真实数据日期，缺额度来源跳过，不强行形成投资推荐。'
    try:
        result=await agent.ask(question,progress=lambda x:print(x,flush=True))
        summary['research']={'report_file':result.get('report_file'),'status':result.get('status'),
                             'harness':result.get('harness_audit'),'model':result.get('model')}
        (directory/'stock-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    except Exception as exc:summary['research']={'error':getattr(exc,'code',type(exc).__name__)}
    # The comparison uses the same issuer-matched primary material, not broad AI substring hits.
    from investment_agent.professional_skills import execute
    filing=await execute(agent,'filing-business-evidence',{'code':'601138.SH','name':'工业富联','terms':['云计算','AI-ASIC','AI-GPU','订单','客户']})
    articles=filing['data']['data']['evidence']
    (directory/'filing-evidence.json').write_text(json.dumps(filing,ensure_ascii=False,indent=2),encoding='utf-8')
    messages=[{'role':'system','content':'根据给定公司报告摘录写一份中文科技行业观察。逐条用原始链接引用；区分已披露事实、公司自述、模型推断、商业兑现和反证。出货量不是确认收入。原文未给数字不得补造，说明资料日期及覆盖缺口，不作实时股票推荐。控制在800汉字内。'},
              {'role':'user','content':json.dumps(articles,ensure_ascii=False)}]
    (directory/'comparison-evidence.json').write_text(json.dumps(articles,ensure_ascii=False,indent=2),encoding='utf-8')
    if articles:
        for provider,client in [('deepseek',DeepSeekClient(settings)),('openai',OpenAIIntelligenceClient(settings))]:
            try:
                msg,usage=await client.complete(messages,allow_tools=False,output_cap=6000)
                (directory/(provider+'-comparison.md')).write_text(msg['content'],encoding='utf-8')
                summary['models'][provider]={'status':'completed','usage':usage,'model':getattr(client,'model',settings.model)}
            except Exception as exc:summary['models'][provider]={'status':'unavailable','code':getattr(exc,'code',type(exc).__name__)}
            print('model',provider,summary['models'][provider]['status'],flush=True)
    else:summary['models']={'status':'no_local_evidence'}
    cleaned=safe(summary,(settings.deepseek_key,settings.mcp_key,settings.skills_key,configuration(ROOT)['key']))
    (directory/'summary.json').write_text(json.dumps(cleaned,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    print('Acceptance saved under data/technology-acceptance',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--live',action='store_true');args=parser.parse_args()
    if not args.live:parser.error('Pass --live to explicitly enable provider/model calls.')
    asyncio.run(main())
