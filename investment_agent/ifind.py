"""Optional read-only iFinD bridge through the configured agent-gw SDK."""
from __future__ import annotations

import asyncio
from datetime import date, timedelta
import io
import json
from pathlib import Path
import uuid

import pandas as pd

from .common import DataError, Result, symbol


APIS = {
    'quote': 'ifind_get_stock_realtime_price',
    'realtime_tech': 'ifind_get_stock_realtime_price',
    'history': 'ifind_get_price',
    'info': 'ifind_get_stock_info',
    'financial_index': 'ifind_get_stock_financial_index',
    'statements': 'ifind_get_financial_statements',
    'business': 'ifind_get_stock_business_segmentation',
    'forecast': 'ifind_get_forecast',
    'holders': 'ifind_get_holder_info',
    'announcements': 'ifind_get_stock_announcement',
}
CATEGORIES = {'capital_structure', 'liquidity', 'efficiency', 'profitability', 'growth', 'cash_coverage'}
STATEMENTS = {'all', 'balance_sheet', 'income_statement', 'cash_flow', 'bs', 'is', 'cf'}


class IFindProvider:
    def __init__(self, settings, client_factory=None):
        self.settings = settings
        self.client_factory = client_factory

    @staticmethod
    def available():
        try:
            import agent_gw  # noqa: F401
            return True
        except ImportError:
            return False

    def _client(self):
        if self.client_factory:
            return self.client_factory()
        try:
            from agent_gw import AgentGwClient
        except ImportError as exc:
            raise DataError('IFIND_SDK_MISSING', '当前 Python 环境缺少 agent-gw，无法调用 iFinD。') from exc
        try:
            return AgentGwClient(timeout=90)
        except ValueError:
            raise DataError('IFIND_CONFIGURATION','iFinD 网关尚未配置有效凭证或连接参数；仅安装 agent-gw SDK 不代表已获得服务权限。可继续使用公开来源。') from None

    @staticmethod
    def _date(value, label, default=None):
        value = value or default
        if not value:
            raise DataError('IFIND_DATE_REQUIRED', label + '不能为空。')
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError as exc:
            raise DataError('IFIND_DATE_INVALID', label + '须为 YYYY-MM-DD。') from exc

    def params(self, operation, ticker, **kwargs):
        if operation not in APIS:
            raise DataError('IFIND_OPERATION', '不支持的 iFinD 只读操作。')
        codes = [symbol(x) for x in str(ticker).replace('，', ',').split(',') if x.strip()]
        if not codes or len(codes) > 3:
            raise DataError('IFIND_TICKERS', '每次须指定 1 至 3 只 A 股。')
        today = date.today()
        params = {'ticker': ','.join(codes), 'format': 'json'}
        if operation in ('quote', 'realtime_tech'):
            params['type'] = 'realtime_price' if operation == 'quote' else 'realtime_tech'
            if kwargs.get('request_time'):
                params['time'] = kwargs['request_time']
        elif operation == 'history':
            start = self._date(kwargs.get('start_date'), '开始日期', (today - timedelta(days=10)).isoformat())
            end = self._date(kwargs.get('end_date'), '结束日期', today.isoformat())
            if start > end or date.fromisoformat(end) - date.fromisoformat(start) > timedelta(days=1096):
                raise DataError('IFIND_DATE_RANGE', '历史行情日期范围无效或超过三年。')
            interval = kwargs.get('interval') or 'D'
            adjust = kwargs.get('adjust') or 'forward'
            if interval not in {'D', 'W', 'M', 'Q', 'Y'} or adjust not in {'forward', 'backward', 'none'}:
                raise DataError('IFIND_PRICE_BASIS', '行情周期或复权方式无效。')
            params.update(start_date=start, end_date=end, interval=interval, adjust=adjust)
        elif operation == 'announcements':
            start = self._date(kwargs.get('start_date'), '开始日期', (today - timedelta(days=30)).isoformat())
            end = self._date(kwargs.get('end_date'), '结束日期', today.isoformat())
            if start > end:
                raise DataError('IFIND_DATE_RANGE', '公告开始日期不能晚于结束日期。')
            params.update(start_date=start, end_date=end)
        else:
            if kwargs.get('request_time'):
                params['request_time'] = self._date(kwargs['request_time'], '查询时点')
            if operation in ('financial_index', 'statements', 'business'):
                params['financial_parameter'] = self._date(kwargs.get('report_date'), '财报报告期')
            if operation == 'financial_index':
                category = kwargs.get('category') or 'profitability'
                if category not in CATEGORIES:
                    raise DataError('IFIND_CATEGORY', '财务指标类别无效。')
                params['category'] = category
            if operation == 'statements':
                statement = kwargs.get('statement') or 'all'
                requested = statement.split(',')
                if not set(requested) <= STATEMENTS:
                    raise DataError('IFIND_STATEMENT', '财务报表类型无效。')
                params['statement'] = statement
        return params

    async def request(self, operation, ticker, **kwargs):
        if not self.settings.enable_ifind:
            raise DataError('DISABLED', 'iFinD 已关闭；未请求该来源。')
        params = self.params(operation, ticker, **kwargs)
        directory = Path(self.settings.root) / 'data' / 'ifind'
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / (uuid.uuid4().hex + '.csv')
        params['file_path'] = str(target)

        def call():
            with self._client() as client:
                response = client.tools.call_data_source_tool({
                    'data_source_name': 'ifind', 'api_name': APIS[operation], 'params': params})
            return response.raw

        raw = await asyncio.to_thread(call)
        if not raw.get('is_success'):
            error = raw.get('error') or {}
            messages = error.get('user') or error.get('assistant') or ['iFinD 未返回数据。']
            text = '\n'.join(str(x) for x in (messages if isinstance(messages, list) else [messages]))
            raise DataError('IFIND_REQUEST_FAILED', text[:1200])
        files = raw.get('files') or []
        rows = []
        for item in files[:1]:
            content = str(item.get('content', '')) if isinstance(item, dict) else ''
            if not content:
                continue
            # Always write beneath our own data directory; ignore server-supplied paths.
            target.write_text(content, encoding='utf-8-sig')
            try:
                frame = pd.read_csv(io.StringIO(content)).replace({pd.NA: None})
                frame = frame.where(pd.notna(frame), None)
                rows = frame.iloc[:300, :100].to_dict(orient='records')
            except (ValueError, pd.errors.ParserError):
                rows = []
        result = raw.get('result') or {}
        assistant = result.get('assistant') or []
        text = '\n'.join(str(x) for x in (assistant if isinstance(assistant, list) else [assistant]))
        data = {'operation': operation, 'ticker': params['ticker'], 'text': text[:30000],
                'rows': rows, 'row_count': len(rows),
                'coverage': 'iFinD 返回结果；日期、报告期、币种和单位以字段及文本为准。'}
        return Result(source='ifind', kind=operation, symbol=params['ticker'], data=data,
                      data_time=params.get('end_date') or params.get('financial_parameter'),
                      metadata={'api': APIS[operation], 'artifacts': [str(target)] if target.exists() else []})
