"""Run the production UI on an ephemeral loopback port and disposable test data."""

from __future__ import annotations

from datetime import date, timedelta
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

import uvicorn

FRONTEND = Path(__file__).resolve().parents[1]
ROOT = FRONTEND.parents[1]
sys.path.insert(0, str(ROOT))

from investment_agent import openai_client
from investment_agent.agent import ResearchAgent
from investment_agent.common import now
from investment_agent.config import Settings
from investment_agent.market import daily_windows, INDICES
from web import desk, server


async def sample_quotes(codes):
    labels = {**INDICES, **desk.SAMPLES}
    return {
        code: {
            "name": labels.get(code, code),
            "symbol": code,
            "price": 12.34,
            "change_pct": 2.1,
            "data_time": "2026-06-15T15:00:00+08:00",
            "url": "https://example.org/quote",
        }
        for code in codes
    }


async def sample_bars(settings, code):
    assert settings.root != ROOT
    rows = []
    for n in range(180):
        day = date(2026, 6, 15) - timedelta(days=n)
        if day.weekday() >= 5:
            continue
        rows.append(
            {
                "date": day.isoformat(),
                "open": 12.1,
                "low": 11.5,
                "high": 13.2,
                "close": 12.34 + 0.01 * (n % 15),
                "volume": 150000 + n,
            }
        )
    rows.reverse()
    return {
        "symbol": code,
        "rows": rows,
        "basis": "不复权日线",
        "source": "测试数据",
        "as_of": rows[-1]["date"],
        "metrics": daily_windows(rows),
    }


async def sample_company(settings, code, name):
    assert code in desk.SAMPLES and name == desk.SAMPLES[code] and settings.root != ROOT
    return {
        "symbol": code,
        "name": name,
        "checked_at": now(),
        "warnings": [],
        "limits": "合成示例",
        "financials": {
            "period": "2026-03-31",
            "prior_period": "2025-03-31",
            "published_at": "2026-04-30",
            "source": "测试来源",
            "rows": [{"key": "income", "label": "营业总收入", "current": 2e8, "prior": 1e8, "yoy_pct": 100}],
        },
        "announcements": [
            {
                "title": "测试：一季度报告",
                "url": "https://example.org/company.pdf",
                "published_at": "2026-04-30",
            }
        ],
    }


async def sample_check(settings):
    return {"gpt-6.2-sol": True, "gpt-6.3-astra": True, "gpt-6.2-terra": False}


async def sample_research(self, question, progress=None, history=None):
    assert self.settings.model == "gpt-6.3-astra" and self.settings.root != ROOT
    progress("读取合成示例")
    result = {
        "model": self.settings.model,
        "report": "## 测试研究\n\n仅用于离线验收。",
        "question": question,
        "created_at": now(),
        "trace": [
            {
                "id": "S1",
                "tool": "stock_data",
                "arguments": {"kind": "quote"},
                "result": {
                    "ok": True,
                    "symbol": "601138.SH",
                    "kind": "quote",
                    "data": {"price": 12.34},
                    "data_time": "2026-06-15",
                },
            }
        ],
    }
    target = self.settings.root / "data/reports" / ("e" * 32 + ".json")
    result["report_file"] = str(target.with_suffix(".md"))
    target.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result


def main():
    if not (FRONTEND / "dist/index.html").exists():
        raise SystemExit("请在 web/frontend 先运行 npm run build。")
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        root = Path(tmp)
        (root / "data/reports").mkdir(parents=True)
        shutil.copytree(ROOT / "examples", root / "examples")
        server.ROOT = root
        Settings.load = classmethod(
            lambda cls: Settings(
                root=root,
                model="gpt-6.2-sol",
                openai_key="offline-only",
                enable_miaoxiang=False,
                enable_ifind=False,
            )
        )
        desk.quotes, desk.daily_prices, desk.company_snapshot = sample_quotes, sample_bars, sample_company
        openai_client.check_models, ResearchAgent.ask = sample_check, sample_research

        @server.app.middleware("http")
        async def test_marker(request, call_next):
            if request.url.path == "/api/fixture-only":
                return server.JSONResponse({"scope": "temporary-ui-workspace"})
            return await call_next(request)

        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        http = uvicorn.Server(uvicorn.Config(server.app, log_level="warning"))
        thread = threading.Thread(target=http.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 15
            while not http.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("测试服务启动失败")
                time.sleep(0.04)
            env = {
                k: v
                for k, v in os.environ.items()
                if not any(fragment in k.upper() for fragment in ("KEY", "TOKEN", "PASSWORD", "SECRET"))
            }
            subprocess.run(
                ["node", "tests/workbench.mjs", str(port)], cwd=FRONTEND, env=env, check=True, timeout=150
            )
        finally:
            http.should_exit = True
            thread.join(timeout=8)
            if server._runner is not None:
                server._runner.pool.shutdown()


if __name__ == "__main__":
    main()
