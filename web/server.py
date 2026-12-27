"""Local single-user research API. Credentials stay in the Python process."""

from datetime import datetime
from functools import lru_cache
import json
import math
from pathlib import Path
import re
import threading
import time
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from investment_agent.common import DataError, safe
from investment_agent.research_jobs import BUDGETS, SOURCES, task_settings
from .desk import desk_router
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from investment_agent.config import ROOT, Settings, OPENAI_MODELS
from investment_agent.report_data import catalog, title, source_links, completion_status
from investment_agent.research_runtime import ResearchStore
from investment_agent.sector_screen import PROFILES

app = FastAPI(title="知衡 · 界面服务", docs_url=None, redoc_url=None)
FRONTEND = Path(__file__).parent / "frontend" / "dist"
runner_lock = threading.Lock()
_runner = None
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]", "testserver"])


@app.exception_handler(DataError)
async def data_error(request, exc):
    return JSONResponse({"detail": str(exc), "code": exc.code}, status_code=422)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # Do not reflect request bodies or secrets in validation errors.
    return JSONResponse({"detail": "输入格式不正确，请检查代码、长度和必填项。"}, status_code=422)


@app.middleware("http")
async def local_requests(request: Request, call_next):
    # A model invocation must come from this local application, not another website.
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            return Response("Origin not allowed", status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    elif request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    else:
        response.headers["Cache-Control"] = "no-cache"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        )
    return response


@lru_cache(maxsize=4)
def _store(root):
    database = ResearchStore(root)
    database.recover_interrupted()
    return database


def store():
    return _store(ROOT)


app.include_router(desk_router(store))


@app.post("/api/models/check")
async def models_check():
    from investment_agent.openai_client import check_models

    return {"models": await check_models(Settings.load())}


def runner():
    global _runner
    with runner_lock:
        if _runner is None:
            from investment_agent.research_jobs import ResearchJobs

            _runner = ResearchJobs(str(ROOT))
        return _runner


def records():
    rows = catalog(ROOT)
    for row in rows:
        row["title"] = row["title"].split("用户自述投资约束", 1)[0].strip()
    return rows


@app.get("/api/bootstrap")
def bootstrap():
    rows = records()
    settings = Settings.load()
    profile = store().setting("investment_profile", {"style": "value", "mode": "auto", "constraints": {}})
    from investment_agent.intelligence.model_client import configuration

    intelligence_config = configuration(ROOT)
    return {
        "reports": rows,
        "public_example": (ROOT / "examples/technology-workflow.json").is_file(),
        "intelligence_model": {
            "provider": intelligence_config["provider"],
            "model": intelligence_config["model"]
            if intelligence_config["provider"] == "openai"
            else settings.deepseek_model,
            "configured": bool(intelligence_config["key"])
            if intelligence_config["provider"] == "openai"
            else bool(settings.deepseek_key),
        },
        "counts": {
            "total": len(rows),
            "ashare": sum(r["category"] == "ashare" for r in rows),
            "intelligence": sum(r["category"] == "intelligence" for r in rows),
        },
        "date": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y年%m月%d日"),
        "profiles": {k: {"label": p["label"], "horizon": p["horizon"]} for k, p in PROFILES.items()},
        "profile": profile,
        "favorites": store().setting("favorite_reports", []),
        "model": settings.model,
        "configured": settings.configured,
        "models": [
            {"id": m, "provider": "openai", "configured": bool(settings.openai_key)} for m in OPENAI_MODELS
        ]
        + [
            {"id": settings.deepseek_model, "provider": "deepseek", "configured": bool(settings.deepseek_key)}
        ],
        "budgets": BUDGETS,
        "tasks": store().recent_tasks(),
        "sources": {
            "public": settings.enable_public,
            "ifind": settings.enable_ifind,
            "miaoxiang": False,
            "choice": settings.enable_choice,
        },
    }


@app.get("/api/reports")
def reports(q: str = "", category: str = "all"):
    return [
        r
        for r in records()
        if (category == "all" or r["category"] == category)
        and q.casefold() in (r["title"] + " " + r["summary"]).casefold()
    ]


def load_result(kind, ident):
    if kind == "example" and ident in ("technology", "intelligence"):
        path = (
            ROOT
            / "examples"
            / ("technology-workflow.json" if ident == "technology" else "technology-intelligence.json")
        )
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    if kind == "report" and re.fullmatch(r"[a-f0-9]{32}", ident):
        path = ROOT / "data" / "reports" / (ident + ".json")
        if path.is_file():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
    if kind == "research" and re.fullmatch(r"\d{4}-\d{2}-\d{2}-[a-f0-9]{8}", ident):
        from investment_agent.report_presentation import load_packet, report_markdown

        packet = load_packet(ROOT, ident)
        path = ROOT / "data" / "ashare" / "runs" / ident / "result.json"
        if packet and path.is_file():
            result = json.loads(path.read_text(encoding="utf-8"))
            return {
                "question": packet["topic"],
                "report": report_markdown(packet, result),
                "created_at": result.get("created_at", packet["cutoff"]),
                "status": result["status"],
                "trace": [
                    {"id": "S1", "tool": "joint_stock_research", "result": {"data": {"run_id": ident}}}
                ],
            }
    raise HTTPException(404, "研究报告不存在，或链接无效。")


@app.get("/api/report/{kind}/{ident}")
def report(kind: str, ident: str):
    result = load_result(kind, ident)
    from investment_agent.reader_evidence import reader_report
    from investment_agent.evidence_summary import evidence_summary

    evidence = evidence_summary(result)
    steps = result.get("research_process") or []
    return {
        "id": ident,
        "kind": kind,
        "title": title(result).split("用户自述投资约束", 1)[0].strip(),
        "report": reader_report(result, ROOT),
        "date": result.get("created_at", ""),
        "status": completion_status(result),
        "sources": source_links(result),
        "coverage": result.get("research_coverage", {}),
        "evidence_count": len(result.get("trace", [])),
        "model": result.get("model"),
        "review_status": result.get("review_status"),
        "usage": result.get("budget_usage", {}),
        "steps": steps,
        "evidence": evidence,
        "harness": result.get("harness_audit", {}),
    }


@app.post("/api/favorite/{kind}/{ident}")
def favorite(kind: str, ident: str):
    load_result(kind, ident)
    database = store()
    favorites = set(database.setting("favorite_reports", []))
    key = kind + ":" + ident
    favorites.symmetric_difference_update({key})
    database.set_setting("favorite_reports", sorted(favorites))
    return {"favorites": sorted(favorites), "favorite": key in favorites}


@app.get("/api/report/{kind}/{ident}/pdf")
def pdf(kind: str, ident: str):
    from investment_agent.report_pdf import build_pdf
    from investment_agent.report_data import projections

    result = load_result(kind, ident)
    return Response(
        build_pdf(result, ROOT, visual_data=projections(result, ROOT)),
        media_type="application/pdf",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''%E7%9F%A5%E8%A1%A1%E7%A0%94%E7%A9%B6%E6%8A%A5%E5%91%8A.pdf"
        },
    )


@app.get("/api/report/{kind}/{ident}/charts")
def charts(kind: str, ident: str):
    from investment_agent.report_data import projections, financial_frame

    result = load_result(kind, ident)
    if kind == "example":
        return result.get("public_charts", {"candles": [], "finances": [], "warnings": []})
    data = projections(result, ROOT)

    def clean(value):
        if isinstance(value, float) and not math.isfinite(value):
            return None
        if isinstance(value, dict):
            return {k: clean(v) for k, v in value.items()}
        if isinstance(value, list):
            return [clean(v) for v in value]
        return value

    return clean(
        {
            "candles": [
                {
                    "label": c["label"],
                    "meta": c["meta"],
                    "rows": json.loads(c["frame"].tail(180).to_json(orient="records", date_format="iso")),
                }
                for c in data["candles"]
            ],
            "finances": [
                {"label": f["label"], "rows": json.loads(financial_frame(f).to_json(orient="records"))}
                for f in data["finances"]
            ],
            "warnings": data["warnings"],
        }
    )


class ResearchRequest(BaseModel):
    question: str = Field(min_length=1, max_length=8000)
    mode: str = "auto"
    style: str = "value"
    reasoning_effort: str = "high"
    constraints: dict = Field(default_factory=dict)
    sources: dict[str, bool] = Field(default_factory=dict)
    model: str | None = None
    budget: str = "standard"
    conversation_id: str | None = None


@app.post("/api/research")
def start_research(body: ResearchRequest):
    question = body.question.strip()
    if not question:
        raise HTTPException(422, "请先输入研究问题。")
    if (
        body.mode not in ("auto", "ashare", "intelligence")
        or body.style not in PROFILES
        or body.reasoning_effort not in ("low", "high", "max")
    ):
        raise HTTPException(422, "研究设置无效。")
    settings = Settings.load()
    question = safe(question, settings.secrets)
    sources = {
        key: body.sources.get(key, False if key == "miaoxiang" else getattr(settings, attr))
        for key, attr in SOURCES.items()
    }
    profile = {
        "style": body.style,
        "mode": body.mode,
        "reasoning_effort": body.reasoning_effort,
        "model": body.model or settings.model,
        "budget": body.budget,
        "sources": sources,
        "constraints": {
            k: safe(str(body.constraints.get(k, ""))[:2000], settings.secrets)
            for k in ("horizon", "risk", "liquidity")
        },
    }
    settings = task_settings(settings, profile)
    if not settings.configured:
        raise HTTPException(422, "请在本机配置所选模型的凭证。")
    if (
        len(question)
        + (
            len(json.dumps(profile["constraints"], ensure_ascii=False)) + 18
            if any(profile["constraints"].values()) and body.mode != "intelligence"
            else 0
        )
        > 8000
    ):
        raise HTTPException(422, "问题和投资约束合计超过 8000 字，请缩短后重试。")
    worker = runner()
    database = worker.store
    cid = body.conversation_id
    if cid:
        if not re.fullmatch("[a-f0-9]{32}", cid):
            raise HTTPException(422, "会话标识无效。")
        with database.connect() as db:
            if not db.execute("SELECT id FROM conversations WHERE id=?", (cid,)).fetchone():
                raise HTTPException(404, "会话不存在。")
    else:
        cid = database.create_conversation()
    tid = database.create_task(cid, question, profile)
    existing = database.task(tid)
    if existing["question"] != question or json.loads(existing["profile"]) != profile:
        raise HTTPException(409, "同一会话已有任务正在运行，请先查看当前进度。")
    database.set_setting("investment_profile", profile)
    worker.start(tid, settings)
    return {"id": tid, "conversation_id": cid}


@app.get("/api/tasks")
def recent():
    store().recover_interrupted()
    return store().recent_tasks()


@app.get("/api/task/{ident}")
def task(ident: str):
    if not re.fullmatch("[a-f0-9]{32}", ident):
        raise HTTPException(404, "研究任务不存在。")
    database = store()
    # Do not copy potentially multi-MB evidence and graph checkpoints every poll.
    with database.connect() as db:
        row = db.execute(
            """SELECT id,conversation_id,question,status,progress,profile,updated,
            CASE WHEN status NOT IN ('queued','running') THEN result END AS result,
            EXISTS(SELECT 1 FROM task_owners WHERE task_id=tasks.id) AS owned
            FROM tasks WHERE id=?""",
            (ident,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "研究任务不存在。")
    if row["status"] in ("queued", "running") and not row["owned"] and time.time() - row["updated"] > 10:
        database.recover_interrupted()
        if database.task_status(ident) == "interrupted":
            return task(ident)
    result = json.loads(row["result"] or "{}")
    profile = json.loads(row["profile"])
    usage = database.task_usage(ident) or result.get("budget_usage", {})
    budget = profile.get("budget", "standard")
    return {k: row[k] for k in ("id", "conversation_id", "question", "status", "progress", "updated")} | {
        "model": profile.get("model") or result.get("model"),
        "mode": profile.get("mode", "auto"),
        "budget": budget,
        "limits": BUDGETS.get(budget),
        "stopping": row["status"] == "cancelled" and bool(row["owned"]),
        "result": {
            "report": result.get("report", ""),
            "report_id": Path(result.get("report_file") or "").stem,
            "date": result.get("created_at", ""),
            "usage": usage,
            "evidence_count": len(result.get("trace", [])),
        },
    }


@app.post("/api/task/{ident}/cancel")
def cancel(ident: str):
    task(ident)
    store().cancel(ident)
    return {"ok": True}


@app.post("/api/task/{ident}/resume")
def resume(ident: str):
    from investment_agent.research_jobs import resume_job

    if not re.fullmatch("[a-f0-9]{32}", ident):
        raise HTTPException(404, "研究任务不存在。")
    try:
        resume_job(runner(), Settings.load(), ident)
    except DataError as exc:
        code = {"TASK_MISSING": 404, "TASK_STATE": 409, "MODEL_BUDGET": 409}.get(exc.code, 422)
        raise HTTPException(code, str(exc)) from None
    return {"ok": True}


@app.get("/api/intelligence")
def intelligence(q: str = "", domain: str = "全部"):
    from investment_agent.intelligence.store import Store, DOMAINS

    database = Store(ROOT)
    rows = database.search(q, {"domain": domain} if domain != "全部" else {}, limit=60)
    return {
        "domains": DOMAINS,
        "events": [
            {
                "id": r["id"],
                "title": (r["analysis"] or {}).get("title_zh") or r["title"],
                "domain": r["domain"],
                "region": r["region"],
                "date": r.get("published"),
                "status": r["analysis_status"],
                "summary": (r["analysis"] or {}).get("summary_zh") or "中文整理尚未完成，可展开原始资料。",
                "star": bool(r["marks"].get("star")),
            }
            for r in rows
        ],
    }


@app.get("/api/intelligence/{ident}")
def event(ident: str):
    from investment_agent.intelligence.store import Store

    if not re.fullmatch("[a-f0-9-]{8,64}", ident):
        raise HTTPException(404, "事件不存在。")
    item = Store(ROOT).event(ident)
    if not item:
        raise HTTPException(404, "事件不存在。")
    return {
        "id": ident,
        "title": (item["analysis"] or {}).get("title_zh") or item["title"],
        "domain": item["domain"],
        "date": item.get("published"),
        "analysis": item["analysis"],
        "articles": [
            {k: a.get(k) for k in ("title", "url", "published", "coverage", "excerpt")}
            for a in item["articles"]
        ],
    }


@app.get("/api/health")
def health():
    return {"ok": True, "service": "zhiheng-web"}


if FRONTEND.is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="assets")

    @app.get("/{path:path}")
    def frontend(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "接口不存在。")
        requested = (FRONTEND / path).resolve()
        if requested.is_relative_to(FRONTEND.resolve()) and requested.is_file():
            return FileResponse(requested)
        return FileResponse(FRONTEND / "index.html")
