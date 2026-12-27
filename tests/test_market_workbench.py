"""Offline market, price provenance and privacy regression checks."""

from datetime import datetime

from fastapi.testclient import TestClient
import pandas as pd
import pytest

from investment_agent.common import DataError, TZ
from investment_agent.config import Settings
from investment_agent.market import equity_code, freshness, parse_quotes, validated_bars, window_metrics
from investment_agent.price_evidence import close_for_valuation, series_metrics
from investment_agent.quant_data import DatasetStore
from investment_agent.research_runtime import ResearchStore
from web import desk, server


def feed(key="sh601138", number="601138", price="11", stamp="20261225150000", pct="10"):
    parts = ["1", "工业富联", number, price, "10"] + [""] * 25 + [stamp, "1", pct]
    return f'v_{key}="' + "~".join(parts) + '";'


def test_quote_identity_clock_and_previous():
    current = datetime(2026, 12, 25, 15, 3, tzinfo=TZ)
    codes = ["601138.SH"]
    q = parse_quotes(feed(), codes, current)[codes[0]]
    assert q["price"] == 11 and q["change_pct"] == 10
    assert q["data_time"].endswith("+08:00") and q["freshness"] == "当日快照"
    assert freshness(q["data_time"], current.replace(day=26)) == "历史快照"
    assert freshness(None, current) == "时间未知"
    assert parse_quotes(feed(pct="-10"), codes, current)[codes[0]]["change_pct"] is None
    for row in [
        feed("sz601138"),
        feed(number="000001"),
        feed(price="NaN"),
        feed(price="0"),
        feed(stamp="20261225165100"),
        feed(stamp="20261131100000"),
        feed(stamp=""),
    ]:
        assert parse_quotes(row, codes, current) == {}


@pytest.mark.parametrize(
    "raw", ["600519.SZ", "000001.SH", "920001.SH", "abc", "601138/../", "510300", "123456"]
)
def test_equity_only(raw):
    with pytest.raises(DataError):
        equity_code(raw)


def test_normalize_days_and_drawdown():
    rows = [
        {"date": f"2026-01-0{i + 5}", "open": p, "high": p + 1, "low": p - 1, "close": p, "volume": 1000}
        for i, p in enumerate([10, 15, 9, 12, 20])
    ]
    bars = validated_bars(rows[::-1], "600519.SH", "2026-01-08")
    metrics = window_metrics(bars, 20)
    assert metrics == {
        "change_pct": 20.0,
        "drawdown_pct": -40.0,
        "first": "2026-01-05",
        "last": "2026-01-08",
        "count": 4,
        "high": 16.0,
        "low": 8.0,
    }
    for bad in (
        rows[0],
        {**rows[0], "high": 5},
        {**rows[0], "volume": -10},
        {**rows[0], "symbol": "000002.SZ"},
        {**rows[0], "date": "2026-01-03"},
    ):
        with pytest.raises(DataError):
            validated_bars([*rows[1:], bad, rows[0]], "600519.SH", "2026-01-09")


def snapshot(root, prices=(10, 15, 9, 12), **options):
    frame = pd.DataFrame(
        [
            {
                "symbol": s,
                "date": f"2026-01-0{i + 5}",
                "open": p * scale,
                "close": p * scale,
                "high": p * scale + 1,
                "low": p * scale - 1,
                "volume": 8000,
            }
            for s, scale in [("000001.SZ", 1), ("601138.SH", 5)]
            for i, p in enumerate(prices)
        ]
    )
    manifest = DatasetStore(root).save(
        frame,
        source="fixture",
        adjustment=options.get("adjustment", "raw"),
        synthetic=options.get("synthetic", False),
    )
    return {"tool": "load_history", "id": "S1", "result": {"ok": True, "data": manifest}}


def test_multi_symbol_valuation_never_uses_another_company_or_future_price(tmp_path):
    evidence = snapshot(tmp_path)
    q = close_for_valuation([evidence], tmp_path, "000001", "2026-01-06")
    assert (q["as_of"], q["price"], q["symbol"]) == ("2026-01-06", 15, "000001.SZ")
    assert close_for_valuation([evidence], tmp_path, "601138.SH", "2026-01-07")["price"] == 45
    assert close_for_valuation([evidence], tmp_path, "600519.SH", "2026-01-07") is None
    for arg in ({"synthetic": True}, {"adjustment": "forward"}):
        assert close_for_valuation([snapshot(tmp_path, **arg)], tmp_path, "601138", "2026-01-07") is None
    other = snapshot(tmp_path, prices=(10, 18, 9, 12))
    with pytest.raises(DataError, match="冲突"):
        close_for_valuation([evidence, other], tmp_path, "000001", "2026-01-06")


def test_series_bound_to_one_complete_ordered_price_vector(tmp_path):
    evidence = snapshot(tmp_path)
    with pytest.raises(DataError):
        series_metrics(evidence, tmp_path)
    for spoof in ([15, 10, 9, 12], [8000, 8000], [10, 12], [2026, 1, 3]):
        with pytest.raises(DataError):
            series_metrics(evidence, tmp_path, code="000001", values=spoof)
    m = series_metrics(evidence, tmp_path, code="000001")
    assert m["total_return_pct"] == pytest.approx(20) and m["max_drawdown_pct"] == pytest.approx(40)
    assert series_metrics(evidence, tmp_path, code="000001", start="2026-01-06", end="2026-01-07")["n"] == 2


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(Settings, "load", lambda: Settings(root=tmp_path))

    async def fetch(codes):
        return parse_quotes(feed(), codes, datetime(2026, 12, 26, tzinfo=TZ))

    monkeypatch.setattr(desk, "quotes", fetch)
    with TestClient(server.app) as client:
        yield client


def test_watchlist_idempotent_review_history_and_private_notes(workspace):
    client = workspace
    for _ in range(2):
        assert client.put("/api/watchlist/601138").status_code == 200
    assert client.get("/api/desk").json()["watchlist"] == ["601138.SH"]
    assert client.put("/api/watchlist/600519.SZ").status_code == 422
    assert (
        client.post("/api/market", json={"symbols": ["601138"]}).json()["quotes"]["601138.SH"]["price"] == 11
    )
    first = client.post(
        "/api/notes/601138", json={"thesis": "私有笔记", "invalidation": "反证", "review_on": "2099-01-01"}
    ).json()
    body = {"thesis": "复核后保留疑问", "review_of": first["id"]}
    assert client.post("/api/notes/300308", json=body).status_code == 409
    assert client.post("/api/notes/601138", json=body).status_code == 200
    assert client.post("/api/notes/601138", json=body).status_code == 409
    assert client.delete("/api/watchlist/601138").status_code == 200
    state = client.get("/api/desk").json()
    assert not state["watchlist"] and state["notes"][1]["reviewed"]
    assert state["notes"][1]["price_time"] == "2026-12-25T15:00:00+08:00"
    assert "私有笔记" not in client.get("/api/bootstrap").text
    assert client.post("/api/notes/601138", json={"thesis": " "}).status_code == 422


def test_stale_fallback_and_failed_refresh(workspace, monkeypatch, tmp_path):
    client = workspace
    request = {"symbols": ["601138"], "refresh": True}
    client.post("/api/market", json=request)
    with ResearchStore(tmp_path).connect() as db:
        db.execute("UPDATE market_snapshots SET updated=0")

    async def offline(*args):
        raise DataError("OFFLINE", "unavailable")

    monkeypatch.setattr(desk, "quotes", offline)
    result = client.post("/api/market", json=request).json()
    assert result["quotes"]["601138.SH"]["fallback"] and result["quotes"]["601138.SH"]["cached"]
    monkeypatch.setattr(desk, "daily_prices", offline)
    assert client.post("/api/market/601138/bars").status_code == 503
    monkeypatch.setattr(Settings, "load", lambda: Settings(root=tmp_path, enable_public=False))
    assert not client.post("/api/market", json=request).json()["enabled"]


def test_local_boundaries(workspace):
    assert workspace.get("/api/desk", headers={"Host": "remote.example"}).status_code == 400
    assert (
        workspace.put("/api/watchlist/601138", headers={"Origin": "https://example.com"}).status_code == 403
    )
    assert workspace.get("/api/desk").headers["cache-control"] == "no-store"
    assert "private" not in workspace.post("/api/market", json={"symbols": "private"}).text


def test_cutoff_and_market_validation():
    from investment_agent.service import completed_session_candidate

    dt = datetime(2026, 12, 28, 15, 45, tzinfo=TZ)
    assert completed_session_candidate(cutoff_hour=16, current=dt) == "2026-12-25"
    assert completed_session_candidate(cutoff_hour=16, current=dt.replace(hour=16)) == "2026-12-28"
    assert completed_session_candidate(cutoff_hour=16, current=dt.replace(day=27, hour=21)) == "2026-12-25"
    with pytest.raises(DataError):
        equity_code("600５19")


def test_history_summary_matches_persisted_frame(tmp_path):
    import asyncio
    from investment_agent.common import Result
    from investment_agent.quant_data import collect_history

    class Fixture:
        settings = Settings(root=tmp_path)
        issue = ""

        async def fetch(self, source, args, action, ttl):
            code = args["code"]
            base = 20 if code == "000001.SZ" else 6
            rows = [
                {"date": f"2026-01-0{i}", "open": p, "high": p + 1, "low": p - 1, "close": p, "volume": 4000}
                for i, p in enumerate([base, base * 2, base, base + 1], 5)
            ]
            return Result(
                source="fixture",
                symbol="601138.SH" if self.issue == "code" else code,
                data={"rows": rows},
                metadata={"adjustment": "forward" if self.issue == "adjustment" else "raw"},
            )

    fixture = Fixture()

    def run():
        return asyncio.run(
            collect_history(fixture, ["000001", "300308"], "2026-01-05", "2026-01-09", "public")
        )

    out = run()
    frame, _ = DatasetStore(tmp_path).load(out["data"]["id"])
    for code, summary in out["price_summary"].items():
        rows = frame[frame.symbol == code].to_dict("records")
        assert summary["close"] == rows[-1]["close"]
        assert summary["windows"]["60"] == window_metrics(rows, 60)
        assert summary["windows"]["60"]["drawdown_pct"] == -50
    for issue in ("code", "adjustment"):
        fixture.issue = issue
        with pytest.raises(DataError) as error:
            run()
        assert error.value.code == "HISTORY_UNAVAILABLE"


def test_public_brief_does_not_use_a_disabled_source(tmp_path, monkeypatch):
    from investment_agent import market
    import asyncio

    async def unavailable(*args):
        raise AssertionError("must not contact market")

    monkeypatch.setattr(market, "public_quote", unavailable)
    with pytest.raises(DataError) as error:
        asyncio.run(market.public_brief(Settings(root=tmp_path, enable_public=False), "601138"))
    assert error.value.code == "PUBLIC_DISABLED"
    assert not list(tmp_path.iterdir())


def test_statement_comparison_uses_prior_year_and_clears_conflicts():
    from investment_agent.company_snapshot import comparison

    asset = {"code": "601138.SH", "name": "工业富联"}

    def statement(end, published, **fields):
        return {
            "row": fields,
            "period": end,
            "published_at": published,
            "report": "test",
            "url": "https://example.org/test",
        }

    rows = [
        statement(
            "2025-09-30", "2025-10-26", TOTAL_OPERATE_INCOME=100, PARENT_NETPROFIT=-10, NETCASH_OPERATE=5
        ),
        statement("2025-12-31", "2026-03-23", TOTAL_OPERATE_INCOME=500),
        statement(
            "2026-09-30", "2026-10-26", TOTAL_OPERATE_INCOME=140, PARENT_NETPROFIT=1, NETCASH_OPERATE=7
        ),
        statement("2026-09-30", "2026-10-26", NETCASH_OPERATE=80),
        statement("2026-09-30", "2026-10-26", NETCASH_OPERATE=7),
        statement("2026-09-30", "2026-11-03", NETCASH_OPERATE=9),
        statement("2026-09-30", "2026-10-27", SECURITY_CODE="300308", TOTAL_OPERATE_INCOME=42),
    ]
    data = comparison(rows, asset, "2026-10-28")
    income, profit, _, cashflow, *_ = data["rows"]
    assert data["prior_period"] == "2025-09-30"
    assert income["label"] == "营业总收入" and income["yoy_pct"] == 40
    assert profit["prior"] == -10 and profit["yoy_pct"] is None
    assert cashflow["conflict"] and cashflow["current"] is None and cashflow["yoy_pct"] is None
    assert comparison(rows, asset, "2026-11-04")["rows"][3]["current"] == 9


def test_only_verified_matching_disclosures_are_links():
    from investment_agent.company_snapshot import disclosure_links

    good = {
        "title": "公告",
        "url": "https://static.cninfo.com.cn/finalpage/1.pdf",
        "source_tier": "official_disclosure",
        "symbol": "601138.SH",
        "published_at": "2026-12-25T01:30:00+08:00",
    }
    records = [
        good,
        good,
        dict(good, symbol="000001.SZ", url="https://static.cninfo.com.cn/x"),
        dict(good, url="https://static.cninfo.com.cn.example.com/test"),
        dict(good, url="javascript:void(0)"),
        dict(good, published_at="2026-12-30", url="https://static.cninfo.com.cn/z"),
    ]
    assert disclosure_links(records, "601138.SH", "2026-12-25") == [
        {"title": "公告", "url": good["url"], "published_at": "2026-12-25"}
    ]


def test_company_endpoint_uses_verified_name_and_survives_outage(workspace, monkeypatch, tmp_path):
    workspace.post("/api/market", json={"symbols": ["601138"]})

    async def fetch(settings, code, expected_name):
        assert expected_name == "工业富联"
        return {
            "symbol": code,
            "name": expected_name,
            "financials": {"period": "2026-09-30"},
            "warnings": [],
            "announcements": [],
        }

    monkeypatch.setattr(desk, "company_snapshot", fetch)
    path = "/api/market/601138/company"
    assert not workspace.post(path).json()["cached"]
    assert workspace.post(path).json()["cached"]
    with ResearchStore(tmp_path).connect() as db:
        db.execute("UPDATE market_snapshots SET updated=0")

    async def unavailable(*args):
        raise DataError("NO_DATA", "取数失败")

    monkeypatch.setattr(desk, "company_snapshot", unavailable)
    fallback = workspace.post(path).json()
    assert fallback["fallback"] and fallback["warnings"] == ["取数失败"]
