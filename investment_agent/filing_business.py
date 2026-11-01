"""Bounded narrative passages from issuer-matched official filing records."""
import asyncio
import re
from pathlib import Path
from .common import Result, DataError


def excerpts(text,terms,limit=8):
    hits=[];seen=set()
    for line in re.split(r'\n\s*\n',text):
        for term in terms:
            position=line.casefold().find(term.casefold())
            if position<0:continue
            passage=line[max(0,position-120):position+650].strip()
            if passage and passage not in seen:
                hits.append({'term':term,'text':passage});seen.add(passage)
            if len(hits)>=limit:return hits
    return hits


async def research(agent,inputs):
    from .ashare_sources import fetch_document
    code,name=inputs.get('code'),inputs.get('name')
    if not code or not name:raise DataError('ISSUER_REQUIRED','请提供已确认的证券代码和公司名称。')
    financials=await agent.financial_data(code,name)
    terms=inputs.get('terms') or ['AI','云计算','服务器','机器人','订单','客户','出货','收入']
    if not isinstance(terms,list) or not 1<=len(terms)<=10 or any(not isinstance(t,str) or not 1<=len(t)<=40 for t in terms):
        raise DataError('FILING_TERMS','关键词需为1至10个短文本。')
    documents=[d for d in financials.get('official_disclosures',{}).get('accepted',[])
               if d.get('symbol')==financials.get('symbol') and not re.search('摘要|英文',d.get('title',''))][:2]
    evidence=[];failures=[]
    for doc in documents:
        async def fetch(doc=doc):
            return Result(source='cninfo_document',data=await fetch_document(doc,agent.settings.root/'data/financial-model/sources'))
        result=await agent.service.fetch('public',{'filing_business':doc['url']},fetch,ttl=86400)
        data=result.data or {}
        path=Path(data.get('local_file','')).with_suffix('.txt') if data.get('local_file') else None
        if result.ok and data.get('status')=='body_retrieved' and path and path.is_file():
            text=await asyncio.to_thread(path.read_text,encoding='utf-8')
            evidence.append({k:doc.get(k) for k in ('title','url','published_at','symbol')}|
                            {'passages':excerpts(text,terms),'coverage':'关键词附近的有限正文摘录；不是全文逐项核验','attribution':'公司披露，未经独立验证'})
        else:failures.append({'url':doc['url'],'status':data.get('status'),'error':result.error})
    return {'evidence_status':'retrieved' if any(e['passages'] for e in evidence) else 'missing',
            'evidence':evidence,'failures':failures,
            'limits':['未匹配不等于公司未披露；需要时调整关键词。','出货量增速、收入绝对额、意向订单和确认收入是不同概念。']}
