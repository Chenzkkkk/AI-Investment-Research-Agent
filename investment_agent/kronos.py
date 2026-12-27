"""Kronos evidence from versioned A-share daily snapshots."""

import asyncio
from datetime import date, timedelta
import json
import os
from pathlib import Path
import subprocess

import numpy as np

from .common import DataError, now, symbol
from .data_quality import validate_calendar
from .quant_data import DatasetStore

LOOKBACK = 64
HORIZON = 5
WINDOWS = 8
SOURCE_REVISION = "67b630e67f6a18c9e9be918d9b4337c960db1e9a"
MODEL_REVISION = "f4e68697d9d5aed55cef5c96aabc3376bcad9f81"
TOKENIZER_REVISION = "26966d0035065a0cae0ebad7af8ece35bc1fb51c"
PRICE_COLUMNS = ["open", "high", "low", "close", "volume", "amount"]
REPORT_RULE = (
    "Kronos是实验性短线情景。只在有情景字段时引用预测，注明日期、复权口径及同一快照上的持平基线误差。"
    "不把预测写成事实、目标价、买卖指令或上涨概率，也不以此调整投资评级或候选排序。"
)


def run_worker(root, jobs):
    home = root / "data/kronos"
    runtime = home / ("runtime/Scripts/python.exe" if os.name == "nt" else "runtime/bin/python")
    if not runtime.is_file():
        raise DataError("KRONOS_SETUP", "Kronos 独立运行环境未安装，见 docs/kronos.md。")
    # The isolated worker needs OS/DLL paths and scratch space, plus no API keys.
    allowed = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LD_LIBRARY_PATH"}
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    env.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    batches = {"validation": jobs[:WINDOWS], "forward": jobs[WINDOWS:]}
    try:
        result = subprocess.run(
            [str(runtime), "-I", str(Path(__file__).with_name("kronos_worker.py")), str(root)],
            input=json.dumps(batches, allow_nan=False).encode("utf-8"),
            capture_output=True, timeout=45, env=env, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        raise DataError("KRONOS_TIMEOUT", "Kronos 本地推理超过 45 秒。") from None
    except (OSError, subprocess.CalledProcessError):
        raise DataError("KRONOS_RUNTIME", "Kronos 推理进程启动或运行失败。") from None
    try:
        payload = json.loads(result.stdout)
        if payload.get("error"):
            raise DataError("KRONOS_RUNTIME", "Kronos 本地模型加载或推理失败：" + payload["error"])
        paths = np.asarray(payload["close_paths"], dtype=float)
        if paths.shape != (len(jobs), HORIZON) or not np.isfinite(paths).all() or (paths <= 0).any():
            raise ValueError("Invalid forecast")
    except (KeyError, AttributeError, TypeError, ValueError):
        raise DataError("KRONOS_OUTPUT", "Kronos 未返回有效的正数收盘价路径。") from None
    return paths


async def next_sessions(service, code, last_bar):
    stamp = now()
    today = date.fromisoformat(stamp[:10])
    anchor = date.fromisoformat(last_bar)
    if (today - anchor).days > 7:
        return [], "历史快照距当前超过七天，仅执行历史对照。"
    end = (today + timedelta(days=21)).isoformat()
    args = {"trade_calendar": 1, "start": last_bar, "end": end}
    result = await service.fetch("public", args, lambda: service.public.request(code, "trade_calendar", last_bar, end), ttl=86400)
    if not result.ok:
        return [], "未取得可核验的交易日历。"
    try:
        sessions = validate_calendar(result.data["calendar"], last_bar, end)
    except (DataError, KeyError, TypeError, ValueError):
        return [], "交易日历覆盖不完整或格式异常。"
    completed = stamp[:10] if stamp[11:13] >= "16" else (today - timedelta(days=1)).isoformat()
    future = [day for day in sessions if day > last_bar][:HORIZON]
    if last_bar not in sessions or any(day <= completed for day in future) or len(future) != HORIZON:
        return [], "行情未覆盖最近已完成交易日，或日历不足五个后续交易日。"
    return future, result.source


async def evaluate(service, dataset_id, code):
    """Compare fixed pre-specified origins, using target dates but no target prices in inference."""
    code = symbol(code)
    root = service.settings.root
    frame, meta = DatasetStore(root).load(dataset_id)
    if meta["synthetic"]:
        raise DataError("KRONOS_SYNTHETIC", "正式研究只接受真实行情快照。")
    required = LOOKBACK + WINDOWS * HORIZON
    bars = frame.loc[frame.symbol == code].tail(required).reset_index(drop=True)
    if len(bars) < required:
        raise DataError("KRONOS_HISTORY", f"需要同一标的至少 {required} 根日线。")
    if (bars.volume <= 0).any() or ("tradable" in bars and not bars.tradable.all()):
        raise DataError("KRONOS_GAP", "输入窗口含停牌或零成交日，暂不生成情景。")
    if bars.date.iloc[LOOKBACK - 1] < "2025-08-02":
        raise DataError("KRONOS_EARLY_DATA", "评估起点须晚于 Kronos-mini 首次公开发布。")

    proxy_windows = 0

    def job(end, dates):
        nonlocal proxy_windows
        window = bars.iloc[end - LOOKBACK:end].copy()
        amount = window.amount.astype(float) if "amount" in window else None
        if amount is None or not (np.isfinite(amount) & (amount > 0)).all():
            proxy_windows += 1
            window["amount"] = window.volume * window[["open", "high", "low", "close"]].mean(axis=1)
        values = window[PRICE_COLUMNS].to_numpy(dtype=np.float32)
        if not np.isfinite(values).all():
            raise DataError("KRONOS_INPUT", "行情数值超出模型可处理范围。")
        return {"bars": values.tolist(), "dates": window.date.tolist(), "targets": dates}

    origins = list(range(LOOKBACK, required, HORIZON))
    jobs = [job(end, bars.date.iloc[end:end + HORIZON].tolist()) for end in origins]
    last_bar = bars.date.iloc[-1]
    future, calendar = await next_sessions(service, code, last_bar)
    if future:
        jobs.append(job(required, future))
    paths = await asyncio.to_thread(run_worker, root, jobs)
    actual = bars.close.iloc[np.array(origins) + HORIZON - 1].to_numpy()
    baseline = bars.close.iloc[np.array(origins) - 1].to_numpy()
    model_error = float(np.mean(np.abs(paths[:WINDOWS, -1] / actual - 1)) * 100)
    baseline_error = float(np.mean(np.abs(baseline / actual - 1)) * 100)
    beats_baseline = model_error < baseline_error
    data = {
        "classification": "实验性模型诊断", "symbol": code, "as_of": last_bar,
        "dataset_id": dataset_id, "dataset_sha256": meta["sha256"], "history_source": meta["source"],
        "adjustment": meta["adjustment"], "unit": "元/股", "model": "NeoQuasar/Kronos-mini",
        "model_revision": MODEL_REVISION, "tokenizer_revision": TOKENIZER_REVISION,
        "source_revision": SOURCE_REVISION, "lookback": LOOKBACK, "horizon": HORIZON,
        "amount_basis": "逐窗口使用来源成交额，缺失时整窗用量 × OHLC均价代理",
        "turnover_proxy_windows": proxy_windows,
        "validation": {"windows": WINDOWS, "first_target_date": jobs[0]["targets"][0], "last_target_date": last_bar,
                       "metric": "第5根观测日线收盘价的平均绝对百分比误差",
                       "model_mape_pct": model_error, "flat_close_mape_pct": baseline_error,
                       "beats_flat_close": beats_baseline},
        "limitations": "单股八个相邻但目标区间不重叠的窗口。缺失日线与公司行动未逐日验证，"
                       "历史对照按观测日线，未计交易成本。结果不证明投资收益或跨股票泛化。",
    }
    if future and beats_baseline:
        data["scenario"] = {"calendar_source": calendar, "target_date": future[-1],
                            "close": round(float(paths[-1, -1]), 4), "anchor_close": float(bars.close.iloc[-1]),
                            "label": "五个交易日后的实验性收盘价情景"}
    else:
        reasons = ([] if future else [calendar]) + ([] if beats_baseline else ["历史对照未超过持平基线。"])
        data["scenario_withheld"] = " ".join(reasons)
    return {"ok": True, "source": "kronos_local", "data_time": last_bar, "data": data}


async def optional_evidence(service, dataset_id, code):
    try:
        return await evaluate(service, dataset_id, code)
    except DataError as exc:
        if exc.code == "TASK_CANCELLED":
            raise
        return {"ok": False, "source": "kronos_local", "error": {"code": exc.code, "message": str(exc)}}
