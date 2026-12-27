"""Read-only public quotes and reproducible price observations. No trading API."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
import math
import re

import httpx

from .common import DataError, Result, TZ, number, symbol

INDICES = {"000001.SH": "上证指数", "399001.SZ": "深证成指", "399006.SZ": "创业板指", "000300.SH": "沪深300"}


def equity_code(raw):
    value = raw.strip().upper()
    if not re.fullmatch(r"[0-9]{6}(?:\.(?:SH|SZ|BJ))?", value):
        raise DataError("EQUITY_CODE", "请输入六位 A 股代码，可带交易所后缀。")
    code = symbol(value)
    # The general symbol helper also accepts funds, indices and mismatched suffixes.
    if not re.fullmatch(
        r"(?:(?:60[0135]|68[89])\d{3}\.SH|(?:00[0123]|30[01])\d{3}\.SZ|(?:[48]\d|92)\d{4}\.BJ)", code
    ):
        raise DataError("EQUITY_CODE", "请输入沪深北 A 股的六位代码，检查交易所后缀。")
    if "." in value and code != value:
        raise DataError("EQUITY_CODE", "股票代码和交易所不匹配。")
    return code


def feed_symbol(code):
    return code[-2:].lower() + code[:6]


def freshness(timestamp, current=None):
    """Describe observation age, never infer a trading calendar from the clock."""
    current = current or datetime.now(TZ)
    try:
        stamp = datetime.fromisoformat(str(timestamp))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=TZ)
        stamp = stamp.astimezone(TZ)
    except (TypeError, ValueError):
        return "时间未知"
    if stamp > current + timedelta(minutes=1):
        return "时间异常"
    if stamp.date() != current.date():
        return "历史快照"
    return "当日快照" if current - stamp <= timedelta(minutes=15) else "当日较早快照"


def positive(value):
    n = number(value)
    return n if n is not None and math.isfinite(n) and n > 0 else None


def parse_quotes(text, codes, current=None):
    """Validate the feed symbol AND the embedded security code for every row."""
    current = current or datetime.now(TZ)
    ids = {feed_symbol(code): code for code in codes}
    quotes = {}
    for ticker, body in re.findall(r'v_([a-z]{2}[0-9]{6})="([^"]*)"', text):
        fields = body.split("~")
        code = ids.get(ticker)
        if not code or len(fields) < 33 or fields[2] != code[:6] or not fields[1].strip():
            continue
        price, previous = map(positive, fields[3:5])
        if price is None or not re.fullmatch(r"\d{14}", fields[30]):
            continue
        try:
            stamp = datetime.strptime(fields[30], "%Y%m%d%H%M%S").replace(tzinfo=TZ)
        except ValueError:
            continue
        if stamp > current + timedelta(minutes=1) or stamp.year < 1990:
            continue
        data_time = stamp.isoformat(timespec="seconds")
        pct = round(float((Decimal(str(price)) / Decimal(str(previous)) - 1) * 100), 2) if previous else None
        if pct == 0:
            pct = 0.0
        reported = number(fields[32])
        # Inconsistent fields are not combined into a misleading daily return.
        if reported is not None and pct is not None and abs(pct - reported) > 0.05:
            pct = None
        quotes[code] = {
            "symbol": code,
            "name": fields[1].strip()[:30],
            "price": price,
            "previous": previous,
            "change_pct": pct,
            "data_time": data_time,
            "freshness": freshness(data_time, current),
            "source": "腾讯证券",
            "unit": "点" if code in INDICES else "元/股",
            "url": "https://gu.qq.com/" + ticker,
        }
    return quotes


async def quotes(codes):
    codes = list(dict.fromkeys(c if c in INDICES else equity_code(c) for c in codes))
    if not 1 <= len(codes) <= 64:
        raise DataError("MARKET_RANGE", "每次最多查询 64 个标的。")
    url = "https://qt.gtimg.cn/q=" + ",".join(map(feed_symbol, codes))
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(6, connect=4), trust_env=True) as client:
            response = await client.get(url)
            response.raise_for_status()
            return parse_quotes(response.content.decode("gb18030", errors="replace"), codes)
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError):
        raise DataError("MARKET_UNAVAILABLE", "公开行情暂不可用。") from None


async def public_quote(code):
    code = equity_code(code)
    row = (await quotes([code])).get(code)
    if not row:
        raise DataError("MARKET_MISSING", "未取得带有效时间的目标股票行情。")
    return Result(
        source="tencent_public_quote",
        symbol=code,
        kind="quote",
        data={**row, "currency": "CNY", "price_basis": "最新价"},
        data_time=row["data_time"],
        time_basis="来源行情时间，北京时间。公开快照可能延迟，不代表可成交价格。",
        metadata={"origin": "腾讯证券公开行情", "url": row["url"]},
    )


def validated_bars(rows, code, cutoff):
    bars = {}
    for r in rows:
        stamp = str(r.get("date", ""))[:10]
        try:
            day = date.fromisoformat(stamp)
        except ValueError:
            raise DataError("BAR_DATE", "日线日期不合法。") from None
        if stamp > cutoff:
            continue
        if day.isoformat() != stamp or day.weekday() >= 5:
            raise DataError("BAR_DATE", "日线含非工作日或日期格式异常。")
        if stamp in bars or r.get("symbol", code) != code:
            raise DataError("BAR_SYMBOL", "日线出现重复日期或不同标的。")
        op, hi, lo, close = (positive(r.get(k)) for k in ("open", "high", "low", "close"))
        volume = number(r.get("volume"))
        if None in (op, hi, lo, close) or not (lo <= min(op, close) <= max(op, close) <= hi):
            raise DataError("BAR_PRICE", "日线价格关系异常。")
        if volume is not None and (not math.isfinite(volume) or volume < 0):
            raise DataError("BAR_VOLUME", "日线成交量不合法。")
        bars[stamp] = {"date": stamp, "open": op, "high": hi, "low": lo, "close": close, "volume": volume}
    if len(bars) < 2:
        raise DataError("BAR_SHORT", "缺少足够的有效日线。")
    return [bars[k] for k in sorted(bars)]


def window_metrics(bars, count):
    """Close-to-close change and peak-to-trough drawdown within this exact window."""
    sample = bars[-count:]
    prices = [r["close"] for r in sample]
    peak = prices[0]
    drawdown = 0.0
    for price in prices:
        peak = max(peak, price)
        drawdown = min(drawdown, price / peak - 1)
    return {
        "first": sample[0]["date"],
        "last": sample[-1]["date"],
        "count": len(prices),
        "change_pct": round((prices[-1] / prices[0] - 1) * 100, 2),
        "drawdown_pct": round(drawdown * 100, 2),
        "high": max(r["high"] for r in sample),
        "low": min(r["low"] for r in sample),
    }


def daily_windows(bars):
    return {str(n): window_metrics(bars, n) for n in (20, 60, 120)}


async def daily_prices(settings, code):
    from .public import PublicDataProvider
    from .service import completed_session_candidate

    provider = PublicDataProvider(settings)
    code = equity_code(code)
    cutoff = completed_session_candidate(cutoff_hour=16)
    start = (date.fromisoformat(cutoff) - timedelta(days=295)).isoformat()
    for load in (provider.eastmoney_history, provider.tencent_history):
        try:
            result = await load(code, start, cutoff)
            if result.symbol != code or result.metadata.get("adjustment") != "raw":
                continue
            bars = validated_bars(result.data["rows"], code, cutoff)
            return {
                "symbol": code,
                "rows": bars,
                "as_of": bars[-1]["date"],
                "source": result.metadata["origin"].split("，")[0],
                "basis": "不复权日线",
                "metrics": daily_windows(bars),
            }
        except (httpx.HTTPError, DataError, KeyError, ValueError, TypeError, IndexError):
            continue
    raise DataError("BARS_UNAVAILABLE", "没有取得通过校验的不复权日线。")


async def public_brief(settings, code):
    """One public stock only. No model, saved account data, notes or local reports."""
    import asyncio
    from .common import now

    code = equity_code(code)
    if not settings.enable_public:
        raise DataError("PUBLIC_DISABLED", "未启用公开数据，未请求行情。")
    snapshot, prices = await asyncio.gather(
        public_quote(code), daily_prices(settings, code), return_exceptions=True
    )
    for value in (snapshot, prices):
        if isinstance(value, BaseException) and not isinstance(value, DataError):
            raise value
    result = {"symbol": code, "checked_at": now(), "quote": None, "daily": None, "warnings": []}
    notices = result["warnings"]
    if isinstance(snapshot, DataError):
        notices.append(str(snapshot))
    else:
        result["quote"] = snapshot.data
        if snapshot.data["freshness"] != "当日快照":
            notices.append("报价为" + snapshot.data["freshness"] + "，请按来源时间理解。")
    if isinstance(prices, DataError):
        notices.append(str(prices))
    else:
        result["daily"] = {k: prices[k] for k in ("as_of", "basis", "source", "metrics")}
        result["daily"]["last_close"] = prices["rows"][-1]["close"]
        if result["quote"]:
            stamp = snapshot.data_time
            if stamp[:10] != prices["as_of"]:
                notices.append("报价与最后一根日线日期不同，区间指标只采用日线。")
            elif (
                stamp[11:16] >= "15:00"
                and abs(snapshot.data["price"] - result["daily"]["last_close"]) >= 0.005
            ):
                notices.append("报价与同日收盘价冲突，需核对来源。")
    if not result["daily"] and not result["quote"]:
        raise DataError("NO_MARKET_DATA", "暂无可核验行情或日线。")
    result["basis"] = (
        "公开快照可能延迟。窗口取最后 N 条可得不复权日线，按实际条数计算首尾收盘涨跌及收盘最大回撤，单位为百分数。未计分红、税费或滑点。"
    )
    return result
