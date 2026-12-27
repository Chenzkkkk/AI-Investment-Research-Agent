"""Bounded public statement comparison and links. No model or account access."""

from __future__ import annotations

from datetime import date, timedelta
from urllib.parse import urlsplit
import re

from .common import DataError, now
from .market import equity_code
from .sector_screen import normalize_financials, public_financials

FIELDS = {
    "profit_parent": "归母净利润",
    "profit_ex_items": "扣非归母净利润",
    "operating_cashflow": "经营活动现金流量净额",
    "receivables": "应收账款",
    "inventory": "存货",
}


def comparison(records, asset, cutoff):
    periods = normalize_financials(records, asset, cutoff)["periods"]
    if not periods:
        return None
    latest = periods[0]
    end = latest["period"]
    previous_end = str(int(end[:4]) - 1) + end[4:]
    previous = next((r for r in periods if r["period"] == previous_end), {})
    fields = (
        {"revenue": "营业收入"}
        if latest["values"].get("revenue") is not None
        else {"total_operating_income": "营业总收入"}
    )
    rows = []
    for key, label in {**fields, **FIELDS}.items():
        current = latest["values"].get(key)
        prior = previous.get("values", {}).get(key)
        conflict = key in latest["conflicts"] or key in previous.get("conflicts", [])
        # Percent growth against a negative or zero base is misleading.
        yoy = (
            round((current / prior - 1) * 100, 2)
            if current is not None and prior and prior > 0 and not conflict
            else None
        )
        rows.append(
            {
                "key": key,
                "label": label,
                "current": current,
                "prior": prior,
                "yoy_pct": yoy,
                "conflict": conflict,
            }
        )
    if not any(row["current"] is not None for row in rows):
        return None
    return {
        "period": end,
        "published_at": latest["published_at"],
        "prior_period": previous_end,
        "rows": rows,
        "source": "东方财富公开财报表",
        "unit": "CNY",
    }


def disclosure_links(records, code, cutoff):
    links = {}
    for item in records:
        if item.get("symbol") != code or item.get("source_tier") != "official_disclosure":
            continue
        try:
            published = date.fromisoformat(item["published_at"][:10]).isoformat()
            url = item["url"]
            parsed = urlsplit(url)
            if published > cutoff or parsed.scheme != "https" or parsed.netloc != "static.cninfo.com.cn":
                continue
        except (KeyError, TypeError, ValueError):
            continue
        title = re.sub(r"\s+", " ", item.get("title", "")).strip()[:180]
        if title:
            links[url] = {"title": title, "published_at": published, "url": url}
    return sorted(links.values(), key=lambda r: r["published_at"], reverse=True)[:6]


async def company_snapshot(settings, code, expected_name=None):
    from .ashare_sources import official_disclosures
    from .service import DataService

    code = equity_code(code)
    if not settings.enable_public:
        raise DataError("PUBLIC_DISABLED", "公开数据源已关闭。")
    cutoff = now()[:10]
    service = DataService(settings)
    raw, calls = await public_financials(service, [{"code": code}], cutoff, history_days=800)
    rows = raw.get(code, [])
    names = {
        str(r["row"]["SECURITY_NAME_ABBR"]).replace(" ", "")
        for r in rows
        if r["row"].get("SECURITY_NAME_ABBR")
    }
    if expected_name:
        names.add(expected_name.replace(" ", ""))
    if len(names) != 1:
        raise DataError("ISSUER_MISMATCH", "证券简称缺失或与财报不一致，需先核实标的。")
    name = names.pop()
    asset = {"code": code, "name": name}
    report = comparison(rows, asset, cutoff)
    since = (date.fromisoformat(cutoff) - timedelta(days=180)).isoformat()
    official = await official_disclosures([asset], since, cutoff, report_only=False)
    links = disclosure_links(official.get("accepted", []), code, cutoff)
    if not report and not links:
        raise DataError("COMPANY_NO_DATA", "本次未取得可核验的财报或公告。")
    warnings = []
    if not report or any(not r["ok"] for r in calls):
        warnings.append("部分财报表格未取得，数据可能不完整。")
    if report and any(r["conflict"] for r in report["rows"]):
        warnings.append("同日披露的数字存在冲突，争议值及相应同比已留空。")
    if not links or official.get("errors"):
        warnings.append("公告检索不完整，请到巨潮资讯网补查。")
    if report and (date.fromisoformat(cutoff) - date.fromisoformat(report["period"])).days > 220:
        warnings.append("取得的报告期距离今天已超过 220 天，请检查有无更新。")
    return {
        "symbol": code,
        "name": name,
        "checked_at": now(),
        "financials": report,
        "announcements": links,
        "warnings": warnings,
        "statement_cache": any(r.get("cached") for r in calls),
        "limits": "按可得结构化记录的披露日筛选，未逐项核对原始报表。利润、收入和现金流为年初至期末累计值，应收账款和存货为期末数。公告仅检索近 180 日首 20 条，最多展示 6 条。",
    }
