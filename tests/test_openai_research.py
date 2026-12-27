"""Responses roundtrip, privacy, budgets, worker ownership and restart behavior."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

from investment_agent import config
from investment_agent.agent import ResearchAgent, model_client
from investment_agent.ashare_research import TradingAgentsModel
from investment_agent.common import DataError, Result, safe
from investment_agent.config import Settings
from investment_agent.evidence_summary import citation_gaps
from investment_agent.intelligence.research_agent import IntelligenceResearchAgent
from investment_agent.openai_client import OpenAIClient
from investment_agent.research_jobs import ResearchJobs, task_settings
from investment_agent.research_runtime import ResearchStore
from web import server


def settings(tmp_path):
    return Settings(
        root=tmp_path,
        model="gpt-6.2-sol",
        openai_key="private-openai-marker",
        deepseek_key="private-other-marker",
        enable_miaoxiang=False,
        enable_ifind=False,
    )


def test_explicit_key_file_priority_and_no_ambient_exports(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    for var in ("OPENAI_API_KEY", "DEEPSEEK_API_KEY", "OPENAI_MODEL", "RESEARCH_PROVIDER"):
        monkeypatch.delenv(var, raising=False)
    (tmp_path / ".env").write_text("OPENAI_API_KEY=old\nDEEPSEEK_API_KEY=local\n", encoding="utf-8")
    (tmp_path / "API key.txt").write_text(
        "DEEPSEEK_API_KEY=wrong\nOPENAI_API_KEY=correct-marker\n", encoding="utf-8-sig"
    )
    cfg = Settings.load()
    assert cfg.provider == "openai" and cfg.openai_key == "correct-marker"
    assert cfg.deepseek_key == "local" and "correct-marker" not in repr(cfg)
    assert "DEEPSEEK_API_KEY" not in config.os.environ
    monkeypatch.setenv("OPENAI_API_KEY", "process")
    assert Settings.load().openai_key == "process"
    monkeypatch.setenv("RESEARCH_PROVIDER", "deepseek")
    assert Settings.load().model == "deepseek-flash"


def test_openai_tool_replay_and_trace_privacy(tmp_path):
    cfg = settings(tmp_path)
    sent = []
    encrypted = "opaque-synthetic-sentinel"

    async def post(client, url, **kwargs):
        assert (
            url == "https://api.openai.com/v1/responses"
            and client.headers["authorization"] == "Bearer " + cfg.openai_key
        )
        body = kwargs["json"]
        assert body["store"] is False and cfg.openai_key not in json.dumps(body)
        assert body["reasoning"] == {"effort": "high"}
        names = {tool["name"] for tool in body["tools"]}
        assert "stock_data" in names
        assert not names.intersection(
            {"choice_research", "run_skill", "ifind_research", "official_account_summary"}
        )
        sent.append(body)
        if len(sent) == 1:
            output = [
                {"type": "reasoning", "encrypted_content": encrypted},
                {
                    "type": "function_call",
                    "call_id": "call_x",
                    "name": "stock_data",
                    "arguments": json.dumps({"code": "601138", "kind": "quote"}),
                },
            ]
        else:
            assert body["input"][-3]["encrypted_content"] == encrypted
            assert body["input"][-2]["call_id"] == body["input"][-1]["call_id"] == "call_x"
            assert body["input"][-1]["type"] == "function_call_output"
            assert json.loads(body["input"][-1]["output"])["evidence_id"] == "S1"
            output = [{"type": "message", "content": [{"type": "output_text", "text": "合成测试[S1]。"}]}]
        return httpx.Response(
            200,
            json={"status": "completed", "usage": {"input_tokens": 30, "output_tokens": 8}, "output": output},
        )

    async def stock(**kwargs):
        return Result(source="fixture", data={"price": 1})

    with patch.object(httpx.AsyncClient, "post", post):
        agent = ResearchAgent(cfg, service=SimpleNamespace(stock=stock, calls=0, errors=[]))
        result = asyncio.run(agent.ask("测试工具"))
    assert result["budget_usage"] == {"model_calls": 2, "input_tokens": 60, "output_tokens": 16}
    assert result["model"] == "gpt-6.2-sol" and len(sent) == 2
    assert encrypted not in json.dumps(result)
    assert safe({"reasoning_content": encrypted, "encrypted_content": encrypted}) == {}


@pytest.mark.parametrize("id", ["gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.2-terra"])
def test_exact_task_selection_across_roles(tmp_path, id):
    cfg = task_settings(settings(tmp_path), {"model": id, "mode": "intelligence", "budget": "deep"})
    assert isinstance(model_client(cfg), OpenAIClient)
    assert TradingAgentsModel(cfg).client.model == id
    assert IntelligenceResearchAgent(cfg).client.model == id
    with pytest.raises(DataError):
        task_settings(cfg, {"model": "not-registered"})


def test_tools_respect_allowed_set_and_no_fallback(tmp_path):
    client = OpenAIClient(settings(tmp_path))

    async def bad(_, url, **kw):
        assert [t["name"] for t in kw["json"]["tools"]] == ["financial_model"]
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "output": [
                    {"type": "function_call", "name": "read_public_source", "call_id": "x", "arguments": "{}"}
                ],
            },
        )

    with patch.object(httpx.AsyncClient, "post", bad), pytest.raises(DataError) as exc:
        asyncio.run(client.complete([], allowed_tools=["financial_model"]))
    assert exc.value.code == "OPENAI_TOOL"
    with (
        patch.object(
            httpx.AsyncClient, "post", return_value=httpx.Response(401, text="secret-marker")
        ) as call,
        pytest.raises(DataError) as exc,
    ):
        asyncio.run(client.complete([], False))
    assert (
        call.await_count == 1
        and exc.value.code == "OPENAI_HTTP_401"
        and "secret-marker" not in str(exc.value)
    )


def test_worker_ownership_cancel_complete_and_recovery(tmp_path):
    database = ResearchStore(tmp_path)
    tid = database.create_task(database.create_conversation(), "research", {})
    assert database.claim(tid)
    with database.connect() as db:
        db.execute("UPDATE tasks SET updated=0")
    second = ResearchJobs(tmp_path)
    assert second.store.task_status(tid) == "running"
    database.cancel(tid)
    database.progress(tid, "should not overwrite")
    assert not database.resume(tid)
    database.finish(tid, {"report": "partial"}, "partial")
    assert database.task_status(tid) == "cancelled"
    assert database.resume(tid)
    assert database.claim(tid)
    with database.connect() as db:
        db.execute("UPDATE tasks SET updated=0")
        db.execute("UPDATE task_owners SET started=0")
    database.recover_interrupted()
    assert database.task_status(tid) == "interrupted"


def test_web_settings_resume_and_no_credentials(tmp_path, monkeypatch):
    cfg = settings(tmp_path)
    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(Settings, "load", lambda: cfg)
    started = []
    store = ResearchStore(tmp_path)
    monkeypatch.setattr(
        server, "runner", lambda: SimpleNamespace(store=store, start=lambda tid, s: started.append(s))
    )
    with TestClient(server.app) as web:
        info = web.get("/api/bootstrap")
        assert cfg.openai_key not in info.text and cfg.deepseek_key not in info.text
        assert info.json()["model"] == "gpt-6.2-sol"
        assert web.post("/api/research", json={"question": "test", "model": "unknown"}).status_code == 422
        assert web.post("/api/research", json={"question": "test", "budget": "infinite"}).status_code == 422
        ask = {
            "question": "公开查询 private-openai-marker",
            "model": "gpt-6.3-astra",
            "sources": {"public": False},
            "budget": "quick",
            "reasoning_effort": "low",
        }
        result = web.post("/api/research", json=ask).json()
        tid = result["id"]
        assert cfg.openai_key not in store.task(tid)["question"]
        assert web.post("/api/task/" + tid + "/cancel").status_code == 200
        assert web.post("/api/task/" + tid + "/resume").status_code == 200
        assert len(started) == 2
        assert all(
            c.model == "gpt-6.3-astra"
            and not c.enable_public
            and c.budget == "quick"
            and c.reasoning_effort == "low"
            for c in started
        )
        with store.connect() as db:
            db.execute("INSERT INTO task_usage VALUES(?,5,100,200)", (tid,))
        web.post("/api/task/" + tid + "/cancel")
        assert web.post("/api/task/" + tid + "/resume").status_code == 409


def test_unsupported_references_remain_draft(tmp_path):
    class Fake:
        async def complete(self, *a, **k):
            return {"content": "待核查[S1、S88]。"}, {}

    agent = ResearchAgent(Settings(root=tmp_path), client=Fake())
    agent.trace = [
        {"id": "S1", "tool": "stock_data", "result": {"source": "fixture", "ok": True, "data": {"price": 1}}}
    ]
    result = asyncio.run(agent.ask("测试"))
    assert result["status"] == "partial" and result["citation_gaps"] == ["S88"]
    assert citation_gaps("实际材料[S1]，不存在【S2】", agent.trace) == ["S2"]


def test_cancel_requeue_cannot_activate_a_stale_job(tmp_path):
    store = ResearchStore(tmp_path)
    tid = store.create_task(store.create_conversation(), "queued", {})
    first = store.schedule(tid)
    assert first and store.task_status(tid) == "queued" and store.schedule(tid) is None
    store.cancel(tid)
    assert store.task_status(tid) == "cancelled"
    assert store.resume(tid)
    second = store.schedule(tid)
    assert second and second != first
    assert not store.claim(tid, first) and store.claim(tid, second)
    with store.connect() as db:
        db.execute("UPDATE task_owners SET started=0")
    store.recover_interrupted()
    assert store.task_status(tid) == "interrupted"
