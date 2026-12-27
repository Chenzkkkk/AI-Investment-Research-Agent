"""Backward-compatible configuration for background intelligence jobs."""

from dataclasses import replace

from ..common import DataError
from ..config import local_config, OPENAI_MODELS
from ..openai_client import OpenAIClient


def configuration(root):
    values = local_config(root)
    return {
        "provider": values.get("INTELLIGENCE_PROVIDER", "deepseek").strip().lower(),
        "model": values.get("OPENAI_MODEL", OPENAI_MODELS[0]).strip(),
        "key": values.get("OPENAI_API_KEY", "").strip(),
    }


def make_client(settings):
    from ..agent import model_client

    if settings.task_model:
        return model_client(settings)
    config = configuration(settings.root)
    if config["provider"] == "deepseek":
        return model_client(replace(settings, model=settings.deepseek_model))
    if config["provider"] != "openai":
        raise DataError("INTELLIGENCE_PROVIDER", "情报模型提供方仅支持 deepseek 或 openai。")
    return OpenAIIntelligenceClient(settings, config)


class OpenAIIntelligenceClient(OpenAIClient):
    def __init__(self, settings, config=None):
        super().__init__(settings, config or configuration(settings.root))

    async def complete(self, messages, allow_tools=False, output_cap=None, **kwargs):
        if allow_tools:
            raise DataError("OPENAI_TOOLS", "后台情报整理不接受工具请求。")
        return await super().complete(messages, False, min(output_cap or 12288, 12288), **kwargs)
