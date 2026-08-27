"""定时调度：启动即抓取一次，之后每 FETCH_INTERVAL_SECONDS 间断性拉取落库。

使用独立守护线程运行常驻循环；手动触发（API）通过事件通知后台线程尽快执行，
接口立即返回（一次完整抓取约 60s，避免请求长时间阻塞/超时）。
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone

from . import db
from .config import FETCH_INTERVAL_SECONDS
from .fetcher import fetch_all

_state = {
    "running": False,
    "fetching": False,
    "last_run": None,
    "last_result": None,
    "total_inserted": 0,
    "total_duplicates": 0,
}

_stop = threading.Event()
_trigger_event = threading.Event()
_thread = None
_lock = threading.Lock()


def _run_once() -> dict:
    """执行一次抓取并落库，返回汇总。"""
    res = fetch_all()
    agg = {"inserted": 0, "duplicates": 0}
    if res["rows"]:
        r = db.insert_articles(res["rows"])
        agg["inserted"] = r["inserted"]
        agg["duplicates"] = r["duplicates"]
    for s in res["per_source"]:
        db.log_fetch(s["source"], s["query"], s["fetched"], s["inserted"],
                     s["duplicates"], s["status"], s["error"])
    summary = {
        "run_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "unique_rows": len(res["rows"]),
        "inserted": agg["inserted"],
        "duplicates": agg["duplicates"],
        "sources": res["per_source"],
    }
    _state["last_run"] = summary["run_at"]
    _state["last_result"] = summary
    _state["total_inserted"] += agg["inserted"]
    _state["total_duplicates"] += agg["duplicates"]
    return summary


def _run_once_safe() -> None:
    try:
        _run_once()
    except Exception as e:
        _state["last_result"] = {"error": str(e)[:300]}


def _thread_loop() -> None:
    _state["running"] = True
    try:
        _state["fetching"] = True
        _run_once_safe()  # 启动即抓一次，保证页面有数据
        _state["fetching"] = False
        while not _stop.is_set():
            # 每 1s 轮询一次，期间可被「手动触发」或「停止」提前唤醒
            waited = 0
            while (waited < FETCH_INTERVAL_SECONDS
                   and not _stop.is_set()
                   and not _trigger_event.is_set()):
                _stop.wait(1)
                waited += 1
            if _stop.is_set():
                break
            _trigger_event.clear()
            _state["fetching"] = True
            _run_once_safe()
            _state["fetching"] = False
    finally:
        _state["running"] = False
        _state["fetching"] = False


def start(app=None) -> None:
    """启动后台守护线程（仅一次）。"""
    global _thread
    with _lock:
        if _thread is not None and _thread.is_alive():
            return
        _stop.clear()
        _trigger_event.clear()
        _thread = threading.Thread(target=_thread_loop, name="news-scheduler", daemon=True)
        _thread.start()


def stop() -> None:
    _stop.set()


def trigger() -> dict:
    """提交一次手动抓取（非阻塞，后台线程尽快执行，接口立即返回）。"""
    _trigger_event.set()
    return {"queued": True, "message": "抓取任务已提交，后台执行中"}


def get_state() -> dict:
    return dict(_state)
