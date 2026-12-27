"""Stateless Responses adapter for the local Agent's registered functions."""

from __future__ import annotations

import httpx

from .common import DataError
from .config import OPENAI_MODELS
from .research_runtime import ACTIVE_BUDGET

BASE = "https://api.openai.com/v1"


async def _request(settings, key, payload=None):
    if not key:
        raise DataError("MISSING_OPENAI_KEY", "请在 API key.txt 或 .env 中配置 OPENAI_API_KEY。")
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(240 if payload else 15, connect=12),
            trust_env=settings.openai_use_system_proxy,
            headers={"Authorization": "Bearer " + key},
            follow_redirects=False,
        ) as client:
            if payload is None:
                response = await client.get(BASE + "/models")
            else:
                response = await client.post(BASE + "/responses", json=payload)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, OSError):
        raise DataError(
            "OPENAI_CONNECTION", "OpenAI 连接失败，请检查网络和系统代理。未自动重试或切换模型。"
        ) from None
    if response.status_code != 200:
        msg = {
            400: "请求格式或模型参数不受支持",
            401: "凭证无效",
            403: "项目没有访问权限",
            404: "该模型对当前项目不可用",
            429: "额度不足或触发限流",
        }.get(response.status_code, "服务暂时不可用")
        # Provider error bodies can contain credentials and private prompt fragments.
        raise DataError(
            f"OPENAI_HTTP_{response.status_code}",
            f"OpenAI {msg}（HTTP {response.status_code}）。未自动重试。",
        )
    try:
        data = response.json()
        if isinstance(data, dict):
            return data
    except ValueError:
        pass
    raise DataError("OPENAI_PROTOCOL", "OpenAI 返回的数据无法解析。")


async def check_models(settings):
    data = await _request(settings, settings.openai_key)
    if not isinstance(data.get("data"), list):
        raise DataError("OPENAI_PROTOCOL", "无法读取模型清单。")
    visible = {x.get("id") for x in data["data"] if isinstance(x, dict)}
    return {model: model in visible for model in OPENAI_MODELS}


class OpenAIClient:
    supports_tools = True

    def __init__(self, settings, config=None):
        self.settings = settings
        self.model = config["model"] if config else settings.model
        self._key = config["key"] if config else settings.openai_key
        self.last_response_metadata = {}
        # Replay the original ordered output only within this live client. Never
        # put reasoning items, encrypted blobs or response IDs into checkpoints.
        self._turns = {}

    def _input(self, messages):
        items = []
        for message in messages:
            role = message["role"]
            if role == "tool":
                items.append(
                    {
                        "type": "function_call_output",
                        "call_id": message["tool_call_id"],
                        "output": message["content"],
                    }
                )
            elif message.get("tool_calls"):
                calls = message["tool_calls"]
                key = tuple(call["id"] for call in calls)
                if key in self._turns:
                    items.extend(self._turns[key])
                else:
                    # Restarted tasks only have the public function transcript.
                    if message.get("content"):
                        items.append({"role": "assistant", "content": message["content"]})
                    items.extend(
                        {"type": "function_call", "call_id": c["id"], **c["function"]} for c in calls
                    )
            else:
                items.append({"role": role, "content": message.get("content") or ""})
        return items

    async def complete(
        self, messages, allow_tools=True, output_cap=None, allowed_tools=None, reasoning_effort=None
    ):
        from .agent import available_tools

        if not self._key:
            raise DataError("MISSING_OPENAI_KEY", "未配置 OPENAI_API_KEY。")
        functions = available_tools(self.settings, allowed_tools) if allow_tools else []
        # Existing schemas contain optional arguments and open-ended skill inputs.
        # Local JSON Schema validation is authoritative before dispatch.
        tools = [{"type": "function", **t["function"], "strict": False} for t in functions]
        effort = reasoning_effort or self.settings.reasoning_effort
        if effort == "max" and self.model != "gpt-6.3-astra":
            effort = "xhigh"
        body = {
            "model": self.model,
            "input": self._input(messages),
            "store": False,
            "reasoning": {"effort": effort},
        }
        if tools:
            body["tools"] = tools
        budget = ACTIVE_BUDGET.get()
        requested = min(output_cap or self.settings.max_output_tokens, self.settings.max_output_tokens)
        estimate, limit = budget.reserve([*messages, *tools], requested) if budget else (0, requested)
        if limit < 16:
            raise DataError("MODEL_BUDGET", "剩余输出预算不足，证据已保留。")
        body["max_output_tokens"] = limit
        data = await _request(self.settings, self._key, body)
        raw = data.get("usage") or {}
        usage = {
            "prompt_tokens": raw.get("input_tokens", estimate),
            "completion_tokens": raw.get("output_tokens", 0),
        }
        usage["total_tokens"] = sum(usage.values())
        if budget:
            budget.record(estimate, usage)
        if data.get("status") != "completed":
            raise DataError("OPENAI_INCOMPLETE", "GPT 输出未完成，已保留证据，不作为完整报告。")
        if budget and budget.cancelled and budget.cancelled():
            raise DataError("TASK_CANCELLED", "已停止研究。")
        output = data.get("output") or []
        text, calls = [], []
        allowed = {t["name"] for t in tools}
        for item in output:
            if item.get("type") == "message":
                text.extend(c["text"] for c in item["content"] if c.get("type") == "output_text")
            elif item.get("type") == "function_call":
                if (
                    item.get("name") not in allowed
                    or not item.get("call_id")
                    or not isinstance(item.get("arguments"), str)
                ):
                    raise DataError("OPENAI_TOOL", "模型请求了未开放或格式异常的工具，未执行。")
                calls.append(
                    {
                        "type": "function",
                        "id": item["call_id"],
                        "function": {"name": item["name"], "arguments": item["arguments"]},
                    }
                )
        message = {"role": "assistant", "content": "\n".join(text).strip()}
        if calls:
            ids = tuple(c["id"] for c in calls)
            if len(set(ids)) != len(calls) or len(calls) > 36:
                raise DataError("OPENAI_TOOL", "工具调用标识重复或超过本轮上限。")
            self._turns[ids] = output
            message["tool_calls"] = calls
        elif not message["content"]:
            raise DataError("OPENAI_EMPTY", "GPT 未返回可用正文。")
        self.last_response_metadata = {
            "model": data.get("model", self.model),
            "status": data["status"],
            "reasoning_effort": effort,
        }
        return message, usage
