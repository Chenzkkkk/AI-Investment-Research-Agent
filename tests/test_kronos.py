import asyncio

import numpy as np
import pandas as pd
import pytest

from investment_agent import kronos
from investment_agent.common import Result
from investment_agent.config import Settings
from investment_agent.quant_data import DatasetStore


class CalendarService:
    def __init__(self, root, *, missing=False):
        self.settings = Settings(root=root, enable_kronos=True)
        self.missing = missing

    async def fetch(self, source, args, action, ttl):
        days = pd.date_range(args["start"], args["end"])
        if self.missing:
            days = days[:-1]
        return Result(source="calendar_fixture", data={"calendar": [
            {"calendar_date": day.date().isoformat(), "is_trading_day": str(int(day.dayofweek < 5))}
            for day in days
        ]})


@pytest.fixture
def snapshot(tmp_path):
    dates = pd.bdate_range(end="2026-04-17", periods=110).strftime("%Y-%m-%d")
    close = np.arange(100.0, 210.0)
    frame = pd.DataFrame({"date": dates, "symbol": "601138.SH", "open": close, "high": close,
                          "low": close, "close": close, "volume": 1000, "amount": close * 900})
    frame.loc[frame.index[-1], "amount"] = np.nan
    return DatasetStore(tmp_path).save(frame, source="test_fixture", adjustment="raw")["id"]


@pytest.mark.parametrize(("missing", "model_advantage", "scenario"), [
    (False, True, True), (True, True, False), (False, False, False),
])
def test_walk_forward_and_scenario_gate(tmp_path, monkeypatch, snapshot, missing, model_advantage, scenario):
    monkeypatch.setattr(kronos, "now", lambda: "2026-04-18T18:00:00+08:00")

    def predict(root, jobs):
        assert len(jobs) == 8 + int(not missing)
        assert all(len(j["bars"]) == 64 and len(j["targets"]) == 5 for j in jobs)
        assert all(j["dates"][-1] < j["targets"][0] for j in jobs)
        assert all(a["targets"][-1] < b["targets"][0] for a, b in zip(jobs, jobs[1:]))
        assert jobs[0]["bars"][-1][-1] == jobs[0]["bars"][-1][3] * 900
        if not missing:
            assert jobs[-1]["bars"][-1][-1] == jobs[-1]["bars"][-1][3] * 1000
        offset = np.arange(1, 6) if model_advantage else -np.arange(1, 6)
        return np.asarray([j["bars"][-1][3] + offset for j in jobs])

    monkeypatch.setattr(kronos, "run_worker", predict)
    result = asyncio.run(kronos.evaluate(CalendarService(tmp_path, missing=missing), snapshot, "601138"))
    data = result["data"]
    assert data["validation"]["beats_flat_close"] is model_advantage
    assert ("scenario" in data) is scenario
    if scenario:
        assert data["scenario"]["target_date"] == "2026-04-24"
        assert data["scenario"]["close"] == 214.0
    else:
        assert data["scenario_withheld"]


def test_missing_worker_preserves_base_research(tmp_path, monkeypatch, snapshot):
    monkeypatch.setattr(kronos, "now", lambda: "2026-04-25T18:00:00+08:00")
    result = asyncio.run(kronos.optional_evidence(CalendarService(tmp_path), snapshot, "601138"))
    assert not result["ok"]
    assert result["error"]["code"] == "KRONOS_SETUP"
