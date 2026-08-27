"""FastAPI 接口层：首页 + 数据 API + 手动触发抓取。"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from . import db, scheduler
from .config import BASE_DIR

INDEX_PATH = os.path.join(BASE_DIR, "static", "index.html")


class NoCacheMiddleware(BaseHTTPMiddleware):
    """对所有响应禁用缓存，避免浏览器/代理长期使用旧页面或旧数据。"""

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers.update({
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        })
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    scheduler.start(app)
    yield
    scheduler.stop()


app = FastAPI(title="AI 前沿新闻热点站", version="1.0.0", lifespan=lifespan)
app.add_middleware(NoCacheMiddleware)


@app.get("/")
async def index():
    if not os.path.exists(INDEX_PATH):
        raise HTTPException(status_code=500, detail="前端页面缺失")
    return FileResponse(INDEX_PATH)


@app.get("/api/articles")
async def api_articles(
    limit: int = Query(50, le=200),
    offset: int = 0,
    language: str = None,
    source: str = None,
    company: str = None,
    topic: str = None,
    q: str = None,
    date: str = None,
):
    return db.get_articles(limit, offset, language, source, company, topic, q, date)


@app.get("/api/trends")
async def api_trends(days: int = Query(14, le=90)):
    return db.get_trends(days)


@app.get("/api/companies")
async def api_companies(days: int = Query(7, le=90), limit: int = Query(20, le=50)):
    return db.get_companies(days, limit)


@app.get("/api/stats")
async def api_stats():
    return db.get_stats()


@app.get("/api/sources")
async def api_sources():
    return db.get_sources()


@app.get("/api/state")
async def api_state():
    return scheduler.get_state()


@app.post("/api/trigger")
async def api_trigger():
    # 非阻塞：仅提交抓取任务，立即返回（完整抓取约 60s，由后台线程执行）
    result = scheduler.trigger()
    return JSONResponse(content={"ok": True, **result})
