"""One in-process worker: survives closing the browser, never duplicate-starts jobs."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
import threading
import time
from .common import DataError, safe
from .config import OPENAI_MODELS
from .research_runtime import ResearchStore, ResearchBudget, ACTIVE_BUDGET


BUDGETS = {
    "quick": {"max_model_calls": 5, "input_limit": 60000, "output_limit": 9000},
    "standard": {"max_model_calls": 16, "input_limit": 220000, "output_limit": 40000},
    "deep": {"max_model_calls": 32, "input_limit": 520000, "output_limit": 90000},
}
SOURCES = {
    "public": "enable_public",
    "ifind": "enable_ifind",
    "miaoxiang": "enable_miaoxiang",
    "choice": "enable_choice",
}


def task_settings(settings, profile):
    model = profile.get("model") or settings.model
    if model not in (*OPENAI_MODELS, settings.deepseek_model):
        raise DataError("INVALID_MODEL", "所选模型未注册。")
    budget = profile.get("budget", "standard")
    if budget not in BUDGETS:
        raise DataError("INVALID_BUDGET", "请选择有效的研究预算。")
    sources = {
        attr: value
        for key, attr in SOURCES.items()
        if isinstance((value := profile.get("sources", {}).get(key)), bool)
    }
    return replace(
        settings,
        model=model,
        task_model=model,
        budget=budget,
        investment_style=profile.get("style", "value"),
        research_mode=profile.get("mode", "auto"),
        reasoning_effort=profile.get("reasoning_effort", "high"),
        **sources,
    )


def resume_job(worker, base, tid):
    """Shared resume rules for the web UI and the legacy Streamlit entry point."""
    task = worker.store.task(tid)
    if not task:
        raise DataError("TASK_MISSING", "研究任务不存在。")
    if task["status"] not in ("partial", "interrupted", "failed", "cancelled"):
        raise DataError("TASK_STATE", "这项研究当前无需继续。")
    profile = json.loads(task["profile"])
    prior = json.loads(task.get("result") or "{}")
    if not profile.get("model"):
        # Stock research originally ran only on DeepSeek. Never replay a legacy
        # task's evidence under the new default just because a key is available.
        if prior.get("model"):
            profile["model"] = prior["model"]
        elif profile.get("mode") == "intelligence":
            from .intelligence.model_client import configuration

            old = configuration(base.root)
            profile["model"] = old["model"] if old["provider"] == "openai" else base.deepseek_model
        else:
            profile["model"] = base.deepseek_model
    settings = task_settings(base, profile)
    if not settings.configured:
        raise DataError("MISSING_KEY", "原模型凭证未配置，未切换提供方。")
    limits = BUDGETS[settings.budget]
    sources = [
        worker.store.task_usage(tid),
        prior.get("budget_usage", {}),
        json.loads(task.get("checkpoint") or "{}").get("budget", {}),
    ]
    for field, limit in (
        ("model_calls", "max_model_calls"),
        ("input_tokens", "input_limit"),
        ("output_tokens", "output_limit"),
    ):
        if max(s.get(field, 0) for s in sources) >= limits[limit]:
            raise DataError("MODEL_BUDGET", "本次预算已用完。如需补查，请新建研究并选择合适的预算。")
    if not worker.store.resume(tid):
        raise DataError("TASK_STATE", "上一请求尚未停止，或此会话正在运行其他任务。")
    worker.start(tid, settings)


class ResearchJobs:
    def __init__(self, root):
        self.store = ResearchStore(root)
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="zh-research")
        self.futures = {}
        self.lock = threading.Lock()
        self.store.recover_interrupted()

    def start(self, tid, settings):
        with self.lock:
            stamp = self.store.schedule(tid)
            if stamp is None:
                return False
            if len(self.futures) >= 32:
                self.futures = {key: f for key, f in self.futures.items() if not f.done()}
            try:
                self.futures[tid] = self.pool.submit(self._run, tid, replace(settings), stamp)
            except RuntimeError:
                self.store.cancel(tid)
                raise DataError("WORKER_UNAVAILABLE", "启动研究线程失败，任务保留在本机。") from None
            return True

    def shutdown(self):
        # No new model call after the user closes the local service.
        with self.lock:
            for tid, future in self.futures.items():
                if not future.done():
                    self.store.cancel(tid)
        self.pool.shutdown(wait=True, cancel_futures=True)

    def _run(self, tid, settings, stamp):
        if not self.store.claim(tid, stamp):
            return
        token = None
        secrets = settings.secrets
        try:
            from .agent import ResearchAgent

            task = self.store.task(tid)
            profile = json.loads(task["profile"])
            settings = task_settings(settings, profile)
            history = self.store.history_before(task)
            budget = ResearchBudget(
                **BUDGETS[settings.budget],
                cancelled=lambda: self.store.task_status(tid) == "cancelled",
                on_usage=lambda b: self.store.record_usage(tid, b),
            )
            saved = json.loads(task.get("checkpoint") or "{}")
            final_usage = json.loads(task.get("result") or "{}").get("budget_usage", {})
            current = self.store.task_usage(tid)
            for k in ("model_calls", "input_tokens", "output_tokens"):
                setattr(
                    budget,
                    k,
                    max(saved.get("budget", {}).get(k, 0), final_usage.get(k, 0), current.get(k, 0)),
                )
            token = ACTIVE_BUDGET.set(budget)
            if budget.cancelled():
                raise DataError("TASK_CANCELLED", "任务已停止。")
            intelligence_mode = settings.research_mode == "intelligence"
            if intelligence_mode:
                from .intelligence.research_agent import IntelligenceResearchAgent

                agent = IntelligenceResearchAgent(settings)
            else:
                agent = ResearchAgent(settings)
            if task["checkpoint"] and not intelligence_mode:
                saved = json.loads(task["checkpoint"])
                if saved.get("graph"):
                    graph = saved["graph"]
                    previous = json.loads(task.get("result") or "{}")
                    # A review-only retry can reuse the draft. Missing evidence must
                    # return to planning rather than immediately returning the same draft.
                    if previous.get("status") == "partial" and not previous.get(
                        "review_status", ""
                    ).startswith("incomplete_"):
                        graph.update(report="", failures={})
                    agent.initial_graph_state = graph
                    agent.coverage.items = saved.get("coverage", agent.coverage.items)
                agent.service.calls = saved.get("data_calls", 0)

            def checkpoint(graph):
                self.store.checkpoint(
                    tid,
                    safe(
                        {
                            "graph": graph,
                            "coverage": getattr(agent, "coverage", {}).items
                            if hasattr(agent, "coverage")
                            else {},
                            "budget": {
                                k: getattr(budget, k)
                                for k in ("model_calls", "input_tokens", "output_tokens")
                            },
                            "data_calls": getattr(getattr(agent, "service", None), "calls", 0),
                        },
                        secrets,
                    ),
                )

            agent.checkpoint_callback = checkpoint
            question = task["question"]
            if not intelligence_mode and any(
                v and v != "未提供" for v in profile.get("constraints", {}).values()
            ):
                question += "\n用户自述投资约束（不是市场数据）：" + json.dumps(
                    profile["constraints"], ensure_ascii=False
                )
            kwargs = {} if intelligence_mode else {"history": history}
            result = asyncio.run(
                agent.ask(question, progress=lambda s: self.store.progress(tid, safe(s, secrets)), **kwargs)
            )
            result["budget_usage"] = {
                k: getattr(budget, k) for k in ("model_calls", "input_tokens", "output_tokens")
            }
            result["model_usage_policy"] = settings.budget
            result = safe(result, secrets)
            saved = json.loads(self.store.task(tid)["checkpoint"] or "{}")
            if saved.get("graph"):
                saved["budget"] = result["budget_usage"]
                self.store.checkpoint(tid, safe(saved, secrets))
            result["task_id"] = tid
            partial = (
                result.get("status") == "partial"
                or any(
                    s in result["report"][:90]
                    for s in ("报告生成未完成", "未生成完整结论", "证据审阅未完成", "最终建议阶段尚未完成")
                )
                or self.store.task(tid)["status"] == "cancelled"
            )
            self.store.finish(tid, result, "partial" if partial else "completed")
        except Exception as exc:
            text = (
                safe(str(exc), secrets)
                if isinstance(exc, DataError)
                else type(exc).__name__ + "：运行失败，已保存进度。"
            )
            # Persist code locations only: no prompts, model reasoning, keys or request URLs.
            import traceback

            diagnostic = {
                "task_id": tid,
                "error_type": type(exc).__name__,
                "code": getattr(exc, "code", None),
                "frames": [
                    {
                        "file": __import__("pathlib").Path(f.filename).name,
                        "line": f.lineno,
                        "function": f.name,
                    }
                    for f in traceback.extract_tb(exc.__traceback__)
                ],
            }
            try:
                with (self.store.path.parent / "research-errors.ndjson").open("a", encoding="utf-8") as log:
                    log.write(json.dumps(diagnostic, ensure_ascii=False) + "\n")
            except OSError:
                pass
            with self.store.connect() as db:
                db.execute("DELETE FROM task_owners WHERE task_id=?", (tid,))
                db.execute(
                    "UPDATE tasks SET status='failed',progress=?,updated=? WHERE id=? AND status='running'",
                    (text, time.time(), tid),
                )
                db.execute(
                    "UPDATE tasks SET progress='已停止，保留了已有进度' WHERE id=? AND status='cancelled'",
                    (tid,),
                )
        finally:
            if token is not None:
                ACTIVE_BUDGET.reset(token)
