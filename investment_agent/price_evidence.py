"""Bind valuation and return calculations to dated observations of one security."""

from datetime import date

import numpy as np

from .common import DataError, symbol
from .report_data import projections
from .service import completed_session_candidate


def close_for_valuation(trace, root, code, valuation_date):
    target = symbol(code)
    try:
        cutoff = min(
            date.fromisoformat(valuation_date).isoformat(), completed_session_candidate(cutoff_hour=16)
        )
    except (ValueError, TypeError):
        raise DataError("VALUATION_DATE", "估值日期格式无效。") from None
    candidates = []
    for record in trace:
        if record.get("tool") not in ("load_history", "execute_professional_skill"):
            continue
        if record.get("result", {}).get("ok") is False:
            continue
        for item in projections({"trace": [record], "created_at": cutoff}, root)["candles"]:
            # Metadata can list the entire portfolio. Only the current frame
            # establishes identity. projections also verifies the snapshot hash.
            if item["meta"].get("adjustment") != "raw" or item["label"] != target:
                continue
            frame = item["frame"]
            rows = frame.loc[(frame.symbol == target) & (frame.date <= cutoff) & (frame.volume > 0)]
            if "tradable" in rows:
                rows = rows.loc[rows.tradable]
            if rows.empty:
                continue
            row = rows.sort_values("date").iloc[-1]
            candidates.append(
                {
                    "price": float(row["close"]),
                    "as_of": row["date"],
                    "symbol": target,
                    "evidence_id": record["id"],
                    "basis": "已保存不复权日线收盘价",
                }
            )
    if not candidates:
        return None
    latest = max(q["as_of"] for q in candidates)
    prices = [q for q in candidates if q["as_of"] == latest]
    if len({q["price"] for q in prices}) != 1:
        raise DataError("PRICE_CONFLICT", "该证券同日不复权收盘价存在冲突，暂停计算安全边际。")
    return prices[-1]


def series_metrics(entry, root, *, code=None, values=None, start=None, end=None):
    from .quant_data import normalize, extract_rows
    import pandas as pd

    result = entry.get("result", {})
    if not result.get("ok"):
        raise DataError("NO_EVIDENCE", "仅接受成功的行情证据。")
    cutoff = completed_session_candidate(cutoff_hour=16)
    frames = []
    if entry.get("tool") == "stock_data" and entry.get("arguments", {}).get("kind") == "history":
        target = symbol(entry["arguments"]["code"])
        if result.get("metadata", {}).get("adjustment") != "raw":
            raise DataError("PRICE_BASIS", "需要明确不复权口径，请先取得历史快照。")
        frame = normalize(pd.DataFrame(extract_rows(result["data"], target)))
        if set(frame.symbol) != {target}:
            raise DataError("PRICE_SYMBOL", "证据的标的与请求不符。")
        frames.append(frame)
    elif entry.get("tool") in ("load_history", "execute_professional_skill"):
        charts = projections({"trace": [entry], "created_at": cutoff}, root)["candles"]
        frames = [c["frame"] for c in charts if c["meta"].get("adjustment") == "raw"]
    if code:
        frames = [frame for frame in frames if set(frame.symbol) == {symbol(code)}]
    if len(frames) != 1:
        raise DataError("PRICE_SYMBOL", "请指定与快照一致的唯一证券，确认日线为不复权。")
    frame = frames[0].sort_values("date")
    try:
        first = date.fromisoformat(start).isoformat() if start else frame.date.min()
        last = date.fromisoformat(end).isoformat() if end else cutoff
    except (ValueError, TypeError):
        raise DataError("PRICE_RANGE", "请使用 YYYY-MM-DD 日期。") from None
    if first > last or last > cutoff:
        raise DataError("PRICE_RANGE", "价格区间无效或晚于最近已收盘工作日。")
    rows = frame.loc[(frame.date >= first) & (frame.date <= last)]
    prices = rows.close.to_numpy(dtype=float)
    if len(prices) < 2 or not np.isfinite(prices).all() or (prices <= 0).any():
        raise DataError("INVALID_SERIES", "需至少两个有效收盘价。")
    if values is not None and not np.array_equal(prices, np.asarray(values, dtype=float)):
        raise DataError("UNSOURCED_VALUES", "输入与该区间的完整收盘序列不一致，拒绝重排或抽取价格。")
    return {
        "ok": True,
        "source": "python_numpy",
        "evidence_id": entry["id"],
        "n": len(prices),
        "symbol": rows.symbol.iloc[0],
        "start": rows.date.iloc[0],
        "end": rows.date.iloc[-1],
        "total_return_pct": float((prices[-1] / prices[0] - 1) * 100),
        "max_drawdown_pct": float((1 - prices / np.maximum.accumulate(prices)).max() * 100),
        "basis": "区间可得不复权收盘价，最大回撤为正幅度，不含分红、手续费或滑点。",
    }
