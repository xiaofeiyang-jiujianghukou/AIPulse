# AIPulse · AI 前沿新闻热点站

> AI 前沿资讯的**每日脉动**：每日百篇级新闻、热点趋势图、热点公司上榜图，历史数据当天落库，并每 30 分钟间断性实时抓取落库。

AIPulse 是一个专注 AI 前沿新闻的聚合站点，零密钥、免费 RSS 即可跑通。

## 架构
- **后端**：FastAPI + SQLite（`ai_news.db`），`feedparser` 解析 Google News RSS（免费、无需密钥）。
- **数据源**：Google News RSS 搜索（中英文多组查询），覆盖广、易达百篇/次。
- **前端**：单页 ECharts 看板（趋势图 + 公司上榜图 + 新闻流），含语言/来源/公司/关键词筛选与自动刷新。
- **调度**：启动即抓一次，之后每 30 分钟（`FETCH_INTERVAL_SECONDS`）拉取去重落库；支持「立即抓取」手动触发。

## 目录
```
app/config.py      数据源、公司/话题词典、调度参数
app/extract.py     公司与话题抽取、语言判定
app/db.py          SQLite 建表/去重落库/趋势/公司榜/统计查询
app/fetcher.py     RSS 抓取与解析
app/scheduler.py   30 分钟定时调度 + 手动触发
app/api.py         FastAPI 接口与首页
static/index.html  前端看板
run.py             启动入口
```

## 运行
```bash
python3.11 -m pip install --break-system-packages -r requirements.txt
python3.11 run.py
# 打开 http://localhost:8000
```

## 主要接口
- `GET /api/articles` 新闻列表（支持 language/source/company/topic/q/date 筛选、分页）
- `GET /api/trends?days=14` 按日热点趋势（总量/英文/中文）
- `GET /api/companies?days=7&limit=20` 热点公司上榜
- `GET /api/stats` 概览统计
- `GET /api/sources` 各源抓取状态
- `POST /api/trigger` 手动触发一次抓取

## 说明与可扩展点
- 公司/话题识别基于词典匹配（中英文别名），可按需在 `config.py` 扩充。
- 历史趋势随运行天数累积；首次运行数据来自 Google News 近期条目。
- 如需生产化：换 Postgres、加去重队列、接入商业新闻 API、做中文本体分词与实体归一。
