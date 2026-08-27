"""SQLite 落库与查询：文章主表 + 抓取日志，趋势/公司榜/统计接口。"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Optional

from .config import DB_PATH

_SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    title_norm  TEXT NOT NULL,
    url         TEXT NOT NULL,
    source      TEXT,
    language    TEXT,
    summary     TEXT,
    companies   TEXT,
    topics      TEXT,
    published_at TEXT,
    fetched_at  TEXT,
    date        TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_articles_title ON articles(title_norm);
CREATE INDEX IF NOT EXISTS idx_articles_date    ON articles(date);
CREATE INDEX IF NOT EXISTS idx_articles_pub     ON articles(published_at);
CREATE INDEX IF NOT EXISTS idx_articles_lang    ON articles(language);
CREATE INDEX IF NOT EXISTS idx_articles_source  ON articles(source);

CREATE TABLE IF NOT EXISTS fetch_log (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at    TEXT,
    source    TEXT,
    query     TEXT,
    fetched   INTEGER,
    inserted  INTEGER,
    duplicates INTEGER,
    status    TEXT,
    error     TEXT
);
"""


def _conn() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=30000")
    return con


def init_db() -> None:
    con = _conn()
    con.executescript(_SCHEMA)
    con.commit()
    con.close()


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _norm_title(title: str) -> str:
    return "".join(title.lower().split())


def insert_articles(rows: list[dict]) -> dict:
    """
    批量落库，按 title_norm 去重。
    rows: [{title, url, source, summary, companies, topics, language, published_at, date}]
    返回 {inserted, duplicates}
    """
    con = _conn()
    inserted = 0
    duplicates = 0
    now = _now_iso()
    for r in rows:
        norm = _norm_title(r["title"])
        try:
            con.execute(
                """INSERT INTO articles
                   (title, title_norm, url, source, language, summary, companies, topics, published_at, fetched_at, date)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    r["title"],
                    norm,
                    r["url"],
                    r.get("source"),
                    r.get("language"),
                    r.get("summary"),
                    json.dumps(r.get("companies", []), ensure_ascii=False),
                    json.dumps(r.get("topics", []), ensure_ascii=False),
                    r.get("published_at"),
                    now,
                    r.get("date"),
                ),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            duplicates += 1
    con.commit()
    con.close()
    return {"inserted": inserted, "duplicates": duplicates}


def log_fetch(source: str, query: str, fetched: int, inserted: int,
              duplicates: int, status: str, error: Optional[str] = None) -> None:
    con = _conn()
    con.execute(
        """INSERT INTO fetch_log (run_at, source, query, fetched, inserted, duplicates, status, error)
           VALUES (?,?,?,?,?,?,?,?)""",
        (_now_iso(), source, query, fetched, inserted, duplicates, status, error),
    )
    con.commit()
    con.close()


def get_trends(days: int = 14) -> dict:
    """返回按日的新闻量时间序列（含语言拆分），以及今日按小时分布。"""
    con = _conn()
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    daily = con.execute(
        """SELECT date, language, COUNT(*) AS c
           FROM articles WHERE date >= ?
           GROUP BY date, language ORDER BY date""",
        (since,),
    ).fetchall()
    hourly_today = con.execute(
        """SELECT substr(published_at,1,13) AS hr, COUNT(*) AS c
           FROM articles WHERE date = (SELECT MAX(date) FROM articles)
           GROUP BY hr ORDER BY hr""",
    ).fetchall()
    con.close()

    dates = sorted({row["date"] for row in daily})
    en = {d: 0 for d in dates}
    zh = {d: 0 for d in dates}
    total = {d: 0 for d in dates}
    for row in daily:
        d, lang, c = row["date"], row["language"], row["c"]
        total[d] += c
        if lang == "zh":
            zh[d] += c
        else:
            en[d] += c
    return {
        "dates": dates,
        "total": [total[d] for d in dates],
        "en": [en[d] for d in dates],
        "zh": [zh[d] for d in dates],
        "hourly_today": [{"hour": r["hr"], "count": r["c"]} for r in hourly_today],
    }


def get_companies(days: int = 7, limit: int = 20) -> list[dict]:
    """返回时间段内被报道次数最多的公司（按文章数计）。"""
    con = _conn()
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    rows = con.execute(
        "SELECT companies FROM articles WHERE date >= ? AND companies != '[]'",
        (since,),
    ).fetchall()
    con.close()
    counts: dict[str, int] = {}
    for row in rows:
        try:
            lst = json.loads(row["companies"])
        except Exception:
            continue
        for c in lst:
            counts[c] = counts.get(c, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:limit]
    return [{"company": k, "count": v} for k, v in ranked]


def get_articles(limit: int = 50, offset: int = 0, language: Optional[str] = None,
                 source: Optional[str] = None, company: Optional[str] = None,
                 topic: Optional[str] = None, q: Optional[str] = None,
                 date: Optional[str] = None) -> list[dict]:
    con = _conn()
    sql = "SELECT * FROM articles WHERE 1=1"
    params: list = []
    if language:
        sql += " AND language = ?"; params.append(language)
    if source:
        sql += " AND source = ?"; params.append(source)
    if company:
        sql += " AND companies LIKE ?"; params.append(f'%"{company}"%')
    if topic:
        sql += " AND topics LIKE ?"; params.append(f'%"{topic}"%')
    if q:
        sql += " AND title LIKE ?"; params.append(f"%{q}%")
    if date:
        sql += " AND date = ?"; params.append(date)
    sql += " ORDER BY published_at DESC LIMIT ? OFFSET ?"
    params += [limit, offset]
    rows = con.execute(sql, params).fetchall()
    con.close()
    return [_row_to_dict(r) for r in rows]


def get_stats() -> dict:
    con = _conn()
    today = (datetime.now(timezone.utc)).strftime("%Y-%m-%d")
    total = con.execute("SELECT COUNT(*) AS c FROM articles").fetchone()["c"]
    today_c = con.execute("SELECT COUNT(*) AS c FROM articles WHERE date = ?", (today,)).fetchone()["c"]
    sources = con.execute(
        "SELECT source, COUNT(*) AS c FROM articles GROUP BY source ORDER BY c DESC"
    ).fetchall()
    companies_total = con.execute(
        "SELECT companies FROM articles WHERE companies IS NOT NULL "
        "AND companies != '[]' AND json_valid(companies) = 1"
    ).fetchall()
    _seen = set()
    for row in companies_total:
        try:
            for c in json.loads(row["companies"]):
                _seen.add(c)
        except Exception:
            continue
    companies_total = len(_seen)
    last = con.execute("SELECT MAX(run_at) AS r FROM fetch_log WHERE status='ok'").fetchone()["r"]
    last_attempt = con.execute("SELECT MAX(run_at) AS r FROM fetch_log").fetchone()["r"]
    con.close()
    return {
        "total": total,
        "today": today_c,
        "source_count": len(sources),
        "company_count": companies_total,
        "last_fetch": last,
        "last_attempt": last_attempt,
        "today_date": today,
        "sources": [{"source": s["source"], "count": s["c"]} for s in sources],
    }


def get_sources() -> list[dict]:
    con = _conn()
    rows = con.execute(
        "SELECT source, query, MAX(run_at) AS last, SUM(fetched) AS fetched, "
        "SUM(inserted) AS inserted, MAX(status) AS status "
        "FROM fetch_log GROUP BY source, query ORDER BY last DESC"
    ).fetchall()
    con.close()
    return [_row_to_dict(r) for r in rows]


def _row_to_dict(r: sqlite3.Row) -> dict:
    d = dict(r)
    for k in ("companies", "topics"):
        try:
            d[k] = json.loads(d[k]) if d[k] else []
        except Exception:
            d[k] = []
    return d
