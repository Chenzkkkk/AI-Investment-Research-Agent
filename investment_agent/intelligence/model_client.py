"""Optional intelligence-only OpenAI client; stock research keeps its own client."""
import os
import httpx
from dotenv import dotenv_values
from ..common import DataError
from ..research_runtime import ACTIVE_BUDGET


def configuration(root):
    # Read each time: adding a key does not silently change the selected provider.
    values = {**dotenv_values(root / '.env'), **os.environ}
    return {'provider': values.get('INTELLIGENCE_PROVIDER', 'deepseek').strip().lower(),
            'model': values.get('OPENAI_MODEL', 'gpt-6.1-sol').strip(),
            'key': values.get('OPENAI_API_KEY', '').strip()}


def make_client(settings):
    config = configuration(settings.root)
    if config['provider'] == 'deepseek':
        from ..agent import DeepSeekClient
        return DeepSeekClient(settings)
    if config['provider'] != 'openai':
        raise DataError('INTELLIGENCE_PROVIDER', '情报模型提供方仅支持 deepseek 或 openai。')
    return OpenAIIntelligenceClient(settings, config)


class OpenAIIntelligenceClient:
    def __init__(self, settings, config=None):
        self.settings = settings
        self.config = config or configuration(settings.root)
        self.model = self.config['model']
        self.last_response_metadata = {}

    async def complete(self, messages, allow_tools=False, output_cap=None, **kwargs):
        if allow_tools:
            raise DataError('OPENAI_TOOLS', '此客户端只用于情报整理；工具由现有研究流程执行。')
        if not self.config['key']:
            raise DataError('MISSING_OPENAI_KEY', '未配置 OPENAI_API_KEY。')
        budget = ACTIVE_BUDGET.get()
        requested = min(output_cap or self.settings.max_output_tokens, 12288)
        estimate, limit = budget.reserve(messages, requested) if budget else (0, requested)
        body = {'model': self.model, 'input': messages, 'store': False,
                'max_output_tokens': limit,
                'reasoning': {'effort': 'high' if self.settings.reasoning_effort in ('high', 'max') else 'low'}}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(180, connect=12), trust_env=False) as client:
                response = await client.post('https://api.openai.com/v1/responses', json=body,
                    headers={'Authorization': 'Bearer ' + self.config['key']})
        except httpx.HTTPError as exc:
            raise DataError('OPENAI_CONNECTION', 'OpenAI 连接失败；未切换模型或重复扣费重试。') from None
        if response.status_code != 200:
            # Never reflect provider error bodies: they can contain request data.
            raise DataError('OPENAI_HTTP_' + str(response.status_code),
                            f'OpenAI 请求失败 HTTP {response.status_code}；请检查权限、额度与模型。')
        data = response.json()
        usage = {'prompt_tokens': data.get('usage', {}).get('input_tokens', 0),
                 'completion_tokens': data.get('usage', {}).get('output_tokens', 0)}
        if budget: budget.record(estimate, usage)
        if data.get('status') != 'completed':
            raise DataError('OPENAI_INCOMPLETE', 'GPT 输出未完成，已保留证据，不作为完整报告。')
        output = '\n'.join(c['text'] for item in data.get('output', []) if item.get('type') == 'message'
                           for c in item.get('content', []) if c.get('type') == 'output_text')
        if not output.strip(): raise DataError('OPENAI_EMPTY', 'GPT 未返回可用正文。')
        self.last_response_metadata = {'model': data.get('model', self.model), 'status': data['status']}
        return {'role': 'assistant', 'content': output}, usage
