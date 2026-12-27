"""Reader-safe evidence dates and limitations. No account details or raw tool inputs."""

import re
from datetime import date

from .common import now
from .research_completion import financial_payload, stage_label


def _day(value):
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        return None


def citation_gaps(markdown, trace):
    """Run before converting S citations to links. Only check IDs, never infer truth."""
    ids = {item.get("id") for item in trace}
    references = {
        sid
        for group in re.findall(r"[\[【]([^\]】\n]+)[\]】]", markdown)
        for sid in re.findall(r"(?<![A-Za-z0-9])S\d+\b", group)
    }
    return sorted(references - ids)


def evidence_summary(result):
    timeline, notices, dates, periods = [], [], [], []
    created = _day(result.get("created_at"))
    missing_ids = result.get("citation_gaps", [])
    if missing_ids:
        notices.append("无法匹配的证据编号：" + "、".join(missing_ids))
    for entry in result.get("trace", []):
        tool = entry.get("tool", "")
        args = entry.get("arguments") or {}
        data = entry.get("result") or {}
        payload = data.get("data")
        stamp = data.get("data_time")
        subject = data.get("symbol")
        failed = data.get("ok") is False
        reason = data.get("error") or {}
        state = "未取得" if failed else "已执行"
        if isinstance(payload, dict):
            subject = subject or payload.get("symbol")
            if tool == "load_history":
                stamp = payload.get("end") or stamp
                if _day(stamp) and not failed:
                    dates.append(_day(stamp))
            if not failed and (
                data.get("kind") == "quote" or (tool == "stock_data" and args.get("kind") == "quote")
            ):
                stamp = stamp or payload.get("data_time")
                if _day(stamp):
                    dates.append(_day(stamp))
                    if created and _day(stamp) > created:
                        notices.append("存在晚于报告日期的报价，需核对时间。")
                else:
                    notices.append("部分报价缺少行情时间，不能用作当前价格。")
            fin = financial_payload(entry)
            if fin:
                rows = fin.get("analysis", {}).get("rows", [])
                periods.extend(d for row in rows if (d := _day(row.get("period"))))
                published = [d for row in rows if (d := _day(row.get("published_at")))]
                if published:
                    stamp = max(published)
                    if created and stamp > created:
                        notices.append("存在晚于报告日期的披露，不得用作当时已知信息。")
                if any(row.get("conflicts") for row in rows):
                    notices.append("财报取数存在冲突，需回到原文核实。")
        timeline.append(
            {
                "id": entry.get("id"),
                "stage": stage_label(tool, args),
                "subject": subject if isinstance(subject, str) else None,
                "state": state,
                "date": _day(stamp),
                "cached": bool(data.get("cached")),
                "error": reason.get("code") if isinstance(reason, dict) else None,
            }
        )
    dates = sorted(set(dates))
    if dates and dates[-1] < now()[:10]:
        notices.append("行情是历史快照，重新判断前请更新报价。")
    if len(dates) > 1:
        notices.append("本次研究使用了不同日期的行情。")
    if result.get("execution_gate", {}).get("incomplete"):
        notices.append("待补查：" + "、".join(result["execution_gate"]["incomplete"]))
    return {
        "timeline": timeline,
        "market_dates": dates,
        "periods": sorted(set(periods), reverse=True),
        "warnings": list(dict.fromkeys(notices)),
        "failed": sum(t["state"] == "未取得" for t in timeline),
    }
