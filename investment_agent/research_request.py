"""Deterministic user constraints; a research node cannot relax the original request."""
import re
from .common import number


def screening_constraints(question):
    text=str(question).split('用户自述投资约束')[0]
    suffix=re.search(r'(?:股票价格|股票价|股价|价格)?\s*([0-9]+(?:\.[0-9]+)?)\s*元\s*(以内|以下|之内|及以下)',text)
    prefix=re.search(r'(不超过|不高于|低于|小于)\s*([0-9]+(?:\.[0-9]+)?)\s*元',text)
    if suffix:return {'price_max':float(suffix[1]),'price_max_inclusive':True,'basis':'用户明确的单股价格条件（元/股），不是估值便宜的证明'}
    if prefix:return {'price_max':float(prefix[2]),'price_max_inclusive':prefix[1] in ('不超过','不高于'),'basis':'用户明确的单股价格条件（元/股），不是估值便宜的证明'}
    return {}


def normalize_topic(question,proposed):
    text=str(question).split('用户自述投资约束')[0]
    if re.search(r'科技(?:领域|行业|板块|股)?',text) and not re.search(r'仅限|只看|只研究',text):return '科技'
    if len(proposed)<=80:return proposed
    for token in ('机器人','人工智能','半导体','软件开发','消费电子','食品饮料','银行'):
        if token in text:return token
    return proposed[:80]


def price_reason(price,constraints):
    cap=constraints.get('price_max')
    if cap is None:return None
    price=number(price)
    if price is None:return '未取得可核验股价，无法确认用户价格上限'
    if price>cap or (not constraints.get('price_max_inclusive',True) and price==cap):
        return f'股价{price:g}元不符合用户要求的'+('不超过' if constraints.get('price_max_inclusive',True) else '低于')+f'{cap:g}元'
    return None
