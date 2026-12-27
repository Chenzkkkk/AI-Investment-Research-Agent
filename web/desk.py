"""Personal watchlist and append-only review notes, separate from model context."""

from __future__ import annotations
import asyncio
from datetime import date, datetime
import json
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, ConfigDict

from investment_agent.common import DataError, now, safe, TZ
from investment_agent.config import Settings
from investment_agent.company_snapshot import company_snapshot
from investment_agent.market import INDICES, equity_code, freshness, quotes, daily_prices

SAMPLES = {
    "601138.SH": "工业富联",
    "300308.SZ": "中际旭创",
    "300124.SZ": "汇川技术",
    "600519.SH": "贵州茅台",
    "300750.SZ": "宁德时代",
}


class QuoteRequest(BaseModel):
    symbols: list[str] = Field(default_factory=list, max_length=50)
    refresh: bool = False


class Note(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    thesis: str = Field(min_length=1, max_length=1200)
    invalidation: str = Field(default="", max_length=600)
    review_on: date | None = None
    review_of: int | None = Field(default=None, gt=0)


def _init(store):
    with store.connect() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS watchlist(
                symbol TEXT PRIMARY KEY, added TEXT NOT NULL, active INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS observation_notes(
                id INTEGER PRIMARY KEY, symbol TEXT NOT NULL, created TEXT NOT NULL, thesis TEXT NOT NULL,
                invalidation TEXT, review_on TEXT, review_of INTEGER, price REAL, price_time TEXT);
            CREATE UNIQUE INDEX IF NOT EXISTS observation_review ON observation_notes(review_of);
            CREATE TABLE IF NOT EXISTS market_snapshots(
                kind TEXT, symbol TEXT, updated REAL, payload TEXT, PRIMARY KEY(kind,symbol));
        """)
    return store


def _read(store, kind, codes):
    with store.connect() as db:
        return {
            r["symbol"]: (r["updated"], json.loads(r["payload"]))
            for r in db.execute(
                f"SELECT * FROM market_snapshots WHERE kind=? AND symbol IN ({','.join('?' for _ in codes)})",
                [kind, *codes],
            )
        }


def _save(store, kind, values):
    with store.connect() as db:
        db.executemany(
            """INSERT INTO market_snapshots VALUES(?,?,?,?)
            ON CONFLICT(kind,symbol) DO UPDATE SET updated=excluded.updated,payload=excluded.payload""",
            [
                (kind, code, time.time(), json.dumps(payload, ensure_ascii=False, allow_nan=False))
                for code, payload in values.items()
            ],
        )


def _stamp(seconds):
    return datetime.fromtimestamp(seconds, TZ).isoformat(timespec="seconds")


def desk_router(get_store):
    api = APIRouter(prefix="/api")
    # Collapse concurrent tab loads. Failed responses never replace a good local snapshot.
    quote_lock = asyncio.Lock()
    bar_slots = asyncio.Semaphore(4)
    company_lock = asyncio.Lock()

    @api.get("/desk")
    def desk():
        store = _init(get_store())
        with store.connect() as db:
            watch = [
                r[0]
                for r in db.execute(
                    "SELECT symbol FROM watchlist WHERE active=1 ORDER BY added DESC,rowid DESC"
                )
            ]
            notes = [
                dict(r)
                for r in db.execute("""SELECT n.*,
                EXISTS(SELECT 1 FROM observation_notes r WHERE r.review_of=n.id) AS reviewed
                FROM observation_notes n ORDER BY n.id DESC""")
            ]
        return {
            "watchlist": watch,
            "indices": INDICES,
            "samples": SAMPLES,
            "notes": notes,
            "today": now()[:10],
        }

    @api.put("/watchlist/{symbol}")
    def follow(symbol: str):
        code = equity_code(symbol)
        with _init(get_store()).connect() as db:
            db.execute("BEGIN IMMEDIATE")
            count = db.execute(
                "SELECT count(*) FROM watchlist WHERE active=1 AND symbol!=?", (code,)
            ).fetchone()[0]
            if count >= 40:
                raise HTTPException(422, "自选已达 40 只，请先移出不再关注的标的。")
            db.execute(
                """INSERT INTO watchlist VALUES(?,?,1) ON CONFLICT(symbol) DO UPDATE
                          SET active=1,added=excluded.added WHERE active=0""",
                (code, now()),
            )
        return {"symbol": code, "active": True}

    @api.delete("/watchlist/{symbol}")
    def unfollow(symbol: str):
        code = equity_code(symbol)
        with _init(get_store()).connect() as db:
            db.execute("UPDATE watchlist SET active=0 WHERE symbol=?", (code,))
        return {"symbol": code, "active": False}

    @api.post("/notes/{symbol}")
    def new_note(symbol: str, body: Note):
        code = equity_code(symbol)
        store = _init(get_store())
        if body.review_on and body.review_on.isoformat() < now()[:10]:
            raise HTTPException(422, "下一次复盘日期不能早于今天。")
        with store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if (
                body.review_of
                and not db.execute(
                    """SELECT id FROM observation_notes WHERE id=? AND symbol=?
                    AND NOT EXISTS(SELECT 1 FROM observation_notes WHERE review_of=?)""",
                    (body.review_of, code, body.review_of),
                ).fetchone()
            ):
                raise HTTPException(409, "原记录不存在、标的不符或已经复盘。")
            row = db.execute(
                "SELECT payload FROM market_snapshots WHERE kind='quote' AND symbol=?", (code,)
            ).fetchone()
            quote = json.loads(row[0]) if row else {}
            note_id = db.execute(
                """INSERT INTO observation_notes(symbol,created,thesis,invalidation,
                review_on,review_of,price,price_time) VALUES(?,?,?,?,?,?,?,?)""",
                (
                    code,
                    now(),
                    safe(body.thesis),
                    safe(body.invalidation),
                    body.review_on.isoformat() if body.review_on else None,
                    body.review_of,
                    quote.get("price"),
                    quote.get("data_time"),
                ),
            ).lastrowid
        return {"id": note_id, "symbol": code}

    @api.post("/market")
    async def market(body: QuoteRequest):
        codes = list(dict.fromkeys([*INDICES, *map(equity_code, body.symbols)]))
        store = _init(get_store())
        enabled = Settings.load().enable_public
        async with quote_lock:
            cached = _read(store, "quote", codes)
            pending = [
                c
                for c in codes
                if c not in cached or time.time() - cached[c][0] > (4 if body.refresh else 45)
            ]
            new = {}
            if pending and enabled:
                try:
                    new = await quotes(pending)
                except DataError:
                    pass
                # Keep a newer snapshot if upstream temporarily regresses.
                new = {
                    k: v
                    for k, v in new.items()
                    if k not in cached or v["data_time"] >= cached[k][1]["data_time"]
                }
                _save(store, "quote", new)
                cached = _read(store, "quote", codes)
        rows = {}
        for code, (stamp, row) in cached.items():
            rows[code] = {
                **row,
                "fetched_at": _stamp(stamp),
                "freshness": freshness(row["data_time"]),
                "cached": code not in new,
                "fallback": (code in pending and code not in new) or not enabled,
            }
        return {"quotes": rows, "missing": [c for c in codes if c not in rows], "enabled": enabled}

    @api.post("/market/{symbol}/bars")
    async def bars(symbol: str, refresh: bool = False):
        code = equity_code(symbol)
        store = _init(get_store())
        settings = Settings.load()
        async with bar_slots:
            stamp, payload = _read(store, "bars", [code]).get(code, (0, None))
            expired = time.time() - stamp > (5 if refresh else 900)
            if expired and settings.enable_public:
                try:
                    data = await asyncio.wait_for(daily_prices(settings, code), timeout=18)
                    if not payload or data["as_of"] >= payload["as_of"]:
                        _save(store, "bars", {code: data})
                        return {**data, "fetched_at": now(), "cached": False, "fallback": False}
                except (DataError, asyncio.TimeoutError):
                    pass
        if not payload:
            raise HTTPException(
                503,
                "未取得可核验日线，请稍后刷新。"
                if settings.enable_public
                else "公开行情已关闭，暂无本地日线。",
            )
        return {
            **payload,
            "cached": True,
            "fallback": expired or not settings.enable_public,
            "fetched_at": _stamp(stamp),
        }

    @api.post("/market/{symbol}/company")
    async def company(symbol: str):
        code = equity_code(symbol)
        store = _init(get_store())
        settings = Settings.load()
        async with company_lock:
            quote = _read(store, "quote", [code]).get(code, (None, {}))[1]
            stamp, cached = _read(store, "company", [code]).get(code, (0, None))
            expected_name = quote.get("name")
            if cached and expected_name and cached["name"] != expected_name.replace(" ", ""):
                cached = None
            if cached and time.time() - stamp < 900:
                return {**cached, "cached": True, "fallback": not settings.enable_public}
            reason = "公开数据源已关闭。"
            if settings.enable_public:
                try:
                    payload = await asyncio.wait_for(
                        company_snapshot(settings, code, expected_name), timeout=24
                    )
                    if (
                        cached
                        and cached.get("financials")
                        and (payload.get("financials") or {}).get("period", "")
                        < cached["financials"]["period"]
                    ):
                        raise DataError("COMPANY_REGRESSION", "本次取得的财报比缓存更早，保留原快照。")
                    _save(store, "company", {code: payload})
                    return {**payload, "cached": False, "fallback": False}
                except DataError as exc:
                    if exc.code == "ISSUER_MISMATCH":
                        raise
                    reason = str(exc)
                except asyncio.TimeoutError:
                    reason = "财报查询超时，请稍后再试。"
        if cached:
            return {**cached, "cached": True, "fallback": True, "warnings": [reason, *cached["warnings"]]}
        raise HTTPException(503, reason)

    return api
