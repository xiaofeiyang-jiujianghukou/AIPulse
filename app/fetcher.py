"""抓取与解析：拉取 Google News RSS，解析字段、抽取标签、归一化日期。"""
from __future__ import annotations

import time
from datetime import datetime, timezone

import feedparser
import requests

from .config import (
    GOOGLE_NEWS_QUERIES,
    MAX_ITEMS_PER_FEED,
    REQUEST_DELAY,
    REQUEST_RETRIES,
    REQUEST_TIMEOUT,
    USER_AGENT,
    build_feed_url,
)
from .extract import extract_all


def _parse_published(entry) -> tuple[str | None, str | None]:
    """返回 (published_at_iso, date_yyyy_mm_dd)，解析失败则用当前 UTC。"""
    now = datetime.now(timezone.utc)
    parsed = None
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        val = entry.get(key)
        if val:
            try:
                parsed = datetime(*val[:6], tzinfo=timezone.utc)
                break
            except Exception:
                parsed = None
    if parsed is None:
        raw = entry.get("published") or entry.get("updated") or entry.get("created")
        if raw:
            try:
                parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            except Exception:
                parsed = None
    if parsed is None:
        parsed = now
    return parsed.strftime("%Y-%m-%d %H:%M:%S"), parsed.strftime("%Y-%m-%d")


def _clean_title(title: str, source: str | None) -> str:
    """去除 Google News 标题末尾的 ' - 来源' 后缀。"""
    t = (title or "").strip()
    if source and t.endswith(f" - {source}"):
        t = t[: -(len(source) + 3)].strip()
    return t


def fetch_feed(spec: dict) -> list[dict]:
    """抓取单个 RSS 源并解析为文章字典列表（空返回时按配置重试，应对偶发限流）。"""
    url = build_feed_url(spec)
    headers = {"User-Agent": USER_AGENT}
    parsed = None
    for attempt in range(REQUEST_RETRIES + 1):
        try:
            resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            parsed = feedparser.parse(resp.content)
            if len(parsed.entries) > 0:
                break
        except Exception:
            parsed = None
        # 空频道/异常：退避后重试
        time.sleep(REQUEST_DELAY * (attempt + 1))
    if parsed is None:
        parsed = feedparser.FeedParserDict()
    out = []
    for entry in parsed.entries[:MAX_ITEMS_PER_FEED]:
        raw_title = entry.get("title", "")
        source = None
        if isinstance(entry.get("source"), dict):
            source = entry["source"].get("title")
        title = _clean_title(raw_title, source)
        if not title:
            continue
        summary = entry.get("summary", "") or ""
        published_at, date = _parse_published(entry)
        companies, topics, lang = extract_all(title, summary)
        out.append({
            "title": title,
            "url": entry.get("link", ""),
            "source": source or "Unknown",
            "summary": _strip_html(summary)[:500],
            "companies": companies,
            "topics": topics,
            "language": lang,
            "published_at": published_at,
            "date": date,
        })
    return out


def _strip_html(html: str) -> str:
    import re
    return re.sub(r"<[^>]+>", "", html or "").strip()


def fetch_all() -> dict:
    """
    遍历全部查询源，聚合文章并做标题去重。
    返回 {rows, per_source: [{source, query, fetched, inserted, duplicates, status, error}]}
    """
    seen: set[str] = set()
    rows: list[dict] = []
    per_source = []
    specs = list(GOOGLE_NEWS_QUERIES)
    import random
    random.shuffle(specs)  # 打散顺序，避免限流系统性命中同一批源
    for spec in specs:
        label = f"{spec['lang']}:{spec['query']}"
        try:
            items = fetch_feed(spec)
            fetched = len(items)
            inserted_here = 0
            dups_here = 0
            for it in items:
                key = "".join(it["title"].lower().split())
                if key in seen:
                    dups_here += 1
                    continue
                seen.add(key)
                rows.append(it)
                inserted_here += 1
            per_source.append({
                "source": label, "query": spec["query"], "fetched": fetched,
                "inserted": inserted_here, "duplicates": dups_here,
                "status": "ok", "error": None,
            })
        except Exception as e:  # 单源失败不影响全局
            per_source.append({
                "source": label, "query": spec["query"], "fetched": 0,
                "inserted": 0, "duplicates": 0, "status": "error", "error": str(e)[:200],
            })
        time.sleep(REQUEST_DELAY)
    return {"rows": rows, "per_source": per_source}


if __name__ == "__main__":
    res = fetch_all()
    print("total unique rows:", len(res["rows"]))
    for s in res["per_source"]:
        print(s)
