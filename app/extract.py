"""实体抽取：从标题+摘要中识别 AI 公司与话题，并判定语言。"""
from __future__ import annotations

import re

from .config import COMPANIES, TOPICS

# 是否含中日韩字符（用于语言判定 + 中文子串匹配）
_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]")


def detect_language(text: str) -> str:
    """含 CJK 字符判定为中文，否则英文。"""
    return "zh" if _CJK_RE.search(text or "") else "en"


def _is_cjk(token: str) -> bool:
    return bool(_CJK_RE.search(token))


def _build_patterns(aliases: list[str]):
    """为每个别名构造匹配正则：英文走词边界，中文走子串。"""
    patterns = []
    for alias in aliases:
        if _is_cjk(alias):
            # 中文别名：直接子串，转义后匹配
            patterns.append(re.compile(re.escape(alias)))
        else:
            # 英文别名：词边界，忽略大小写
            esc = re.escape(alias)
            patterns.append(re.compile(rf"(?<![\w]){esc}(?![\w])", re.IGNORECASE))
    return patterns


# 预编译：规范名 -> [(pattern, alias), ...]
_COMPANY_PATTERNS = {
    name: [(p, alias) for p, alias in zip(_build_patterns(aliases), aliases)]
    for name, aliases in COMPANIES.items()
}
_TOPIC_PATTERNS = {
    topic: [(p, alias) for p, alias in zip(_build_patterns(aliases), aliases)]
    for topic, aliases in TOPICS.items()
}


def extract_companies(text: str) -> list[str]:
    """返回文本中出现的公司规范名（去重，按词典顺序）。"""
    if not text:
        return []
    found = []
    for name in COMPANIES:  # 保持词典顺序，结果稳定
        for pattern, _ in _COMPANY_PATTERNS[name]:
            if pattern.search(text):
                found.append(name)
                break
    return found


def extract_topics(text: str) -> list[str]:
    """返回文本中命中的话题标签（去重）。"""
    if not text:
        return []
    found = []
    for topic in TOPICS:
        for pattern, _ in _TOPIC_PATTERNS[topic]:
            if pattern.search(text):
                found.append(topic)
                break
    return found


def extract_all(title: str, summary: str = "") -> tuple[list[str], list[str], str]:
    """一次性抽取公司、话题、语言。"""
    blob = f"{title}\n{summary}"
    companies = extract_companies(blob)
    topics = extract_topics(blob)
    lang = detect_language(title)
    return companies, topics, lang
