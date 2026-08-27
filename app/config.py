"""全局配置：数据源、AI 公司/话题词典、调度与抓取参数。"""
from __future__ import annotations

import os

# ---------------------------------------------------------------------------
# 路径与调度
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "ai_news.db")

# 间断性实时抓取间隔（秒）。需求：每 30 分钟处理一次。
FETCH_INTERVAL_SECONDS = 30 * 60

# 抓取并发/限速：相邻源之间的最小间隔，避免触发 Google News 限流（过快会返回空频道）
REQUEST_TIMEOUT = 20
REQUEST_DELAY = 2.0
# 单源空返回时的重试次数（应对偶发限流）
REQUEST_RETRIES = 3
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
MAX_ITEMS_PER_FEED = 100  # Google News 单查询最多返回约 100 条

# ---------------------------------------------------------------------------
# 数据源：Google News RSS 搜索（免费、无需密钥、中英文覆盖广）
# 每组：搜索词 + 语言区域参数。同一词在英语区/中文区各搜一次可拿到双语结果。
# ---------------------------------------------------------------------------
# 经实测稳定返回数据（各约 100 条）的查询词；中英文、通用词+公司/技术词搭配覆盖。
GOOGLE_NEWS_QUERIES = [
    # 英文区
    {"query": "artificial intelligence", "hl": "en-US", "gl": "US", "ceid": "US:en", "lang": "en"},
    {"query": "generative AI",           "hl": "en-US", "gl": "US", "ceid": "US:en", "lang": "en"},
    {"query": "ChatGPT",                 "hl": "en-US", "gl": "US", "ceid": "US:en", "lang": "en"},
    {"query": "Gemini",                  "hl": "en-US", "gl": "US", "ceid": "US:en", "lang": "en"},
    {"query": "Anthropic",               "hl": "en-US", "gl": "US", "ceid": "US:en", "lang": "en"},
    {"query": "machine learning",        "hl": "en-US", "gl": "US", "ceid": "US:en", "lang": "en"},
    {"query": "AI startup",              "hl": "en-US", "gl": "US", "ceid": "US:en", "lang": "en"},
    {"query": "Nvidia",                  "hl": "en-US", "gl": "US", "ceid": "US:en", "lang": "en"},
    {"query": "robotics",                "hl": "en-US", "gl": "US", "ceid": "US:en", "lang": "en"},
    # 中文区
    {"query": "人工智能",   "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-CN", "lang": "zh"},
    {"query": "生成式AI",   "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-CN", "lang": "zh"},
    {"query": "DeepSeek",  "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-CN", "lang": "zh"},
    {"query": "智谱",       "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-CN", "lang": "zh"},
    {"query": "AI芯片",     "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-CN", "lang": "zh"},
    {"query": "机器人",     "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-CN", "lang": "zh"},
    {"query": "大模型",     "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-CN", "lang": "zh"},
]


def build_feed_url(spec: dict) -> str:
    q = spec["query"]
    return (
        f"https://news.google.com/rss/search?q={q}"
        f"&hl={spec['hl']}&gl={spec['gl']}&ceid={spec['ceid']}"
    )


# ---------------------------------------------------------------------------
# AI 公司词典：规范名 -> 别名列表（中英文/产品名）
# 抽取时：英文别名走词边界匹配，中文别名走子串匹配。
# ---------------------------------------------------------------------------
COMPANIES: dict[str, list[str]] = {
    "OpenAI": ["OpenAI", "ChatGPT", "GPT-4", "GPT-5", "GPT-4o", "Sora", "DALL-E", "o1", "o3"],
    "Anthropic": ["Anthropic", "Claude"],
    "Google": ["Google", "Gemini", "DeepMind", "Bard", "Google Brain"],
    "Microsoft": ["Microsoft", "Copilot", "Azure OpenAI"],
    "Meta": ["Meta", "Llama", "FAIR"],
    "Nvidia": ["Nvidia", "NVIDIA", "H100", "B200", "Blackwell", "CUDA"],
    "Tesla": ["Tesla"],
    "xAI": ["xAI", "Grok"],
    "Mistral AI": ["Mistral"],
    "Hugging Face": ["Hugging Face", "HuggingFace"],
    "Amazon": ["Amazon", "AWS", "Bedrock", "Alexa"],
    "Apple": ["Apple", "Siri"],
    "Baidu": ["Baidu", "百度", "文心一言", "Ernie", "ERNIE"],
    "Alibaba": ["Alibaba", "阿里巴巴", "通义", "Qwen", "通义千问"],
    "Tencent": ["Tencent", "腾讯", "混元", "Hunyuan"],
    "ByteDance": ["ByteDance", "字节跳动", "豆包", "Doubao"],
    "DeepSeek": ["DeepSeek", "深度求索"],
    "Zhipu AI": ["Zhipu", "智谱", "智谱AI", "GLM"],
    "Moonshot AI": ["Moonshot", "月之暗面", "Kimi"],
    "MiniMax": ["MiniMax"],
    "01.AI": ["01.AI", "零一万物", "Yi-Large"],
    "StepFun": ["StepFun", "阶跃星辰"],
    "Baichuan": ["Baichuan", "百川", "百川智能"],
    "iFlytek": ["iFlytek", "科大讯飞", "讯飞星火", "星火"],
    "Huawei": ["Huawei", "华为", "昇腾", "Ascend", "盘古"],
    "SenseTime": ["SenseTime", "商汤"],
    "Megvii": ["Megvii", "旷视"],
    "Kunlun": ["Kunlun", "昆仑万维", "天工"],
    "Cambricon": ["Cambricon", "寒武纪"],
    "Cohere": ["Cohere"],
    "Perplexity": ["Perplexity"],
    "Stability AI": ["Stability AI", "Stable Diffusion"],
    "Midjourney": ["Midjourney"],
    "Runway": ["Runway"],
    "Character.AI": ["Character.AI", "Character AI"],
    "Suno": ["Suno"],
    "Inflection": ["Inflection"],
    "Databricks": ["Databricks"],
    "Scale AI": ["Scale AI"],
    "IBM": ["IBM", "Watson"],
    "Adobe": ["Adobe", "Firefly"],
    "Salesforce": ["Salesforce", "Einstein"],
    "Oracle": ["Oracle"],
    "Intel": ["Intel", "Gaudi"],
    "AMD": ["AMD", "MI300"],
    "Samsung": ["Samsung"],
    "Xiaomi": ["Xiaomi", "小米"],
    "JD": ["JD", "京东", "言犀"],
    "Meituan": ["Meituan", "美团"],
    "NIO": ["NIO", "蔚来"],
}

# ---------------------------------------------------------------------------
# 话题词典：话题 -> 关键词（用于趋势细分与筛选）
# ---------------------------------------------------------------------------
TOPICS: dict[str, list[str]] = {
    "大模型/LLM": ["LLM", "large language model", "大模型", "大语言模型", "foundation model", "基础模型"],
    "多模态": ["multimodal", "多模态", "vision language", "图文"],
    "Agent/智能体": ["AI agent", "agent", "智能体", "assistant"],
    "RAG": ["RAG", "retrieval-augmented"],
    "机器人/具身": ["robot", "机器人", "embodied", "具身", "humanoid", "人形"],
    "AI芯片": ["AI chip", "AI 芯片", "GPU", "芯片", "TPU", "NPU"],
    "视频生成": ["video generation", "视频生成", "text-to-video", "文生视频"],
    "语音": ["speech", "语音", "text-to-speech", "TTS", "ASR"],
    "开源": ["open source", "开源"],
    "安全/对齐": ["alignment", "对齐", "safety", "安全", "red team", "监管", "regulation"],
    "融资/并购": ["funding", "融资", "raise", "ipo", "收购", "acquisition", "并购", "估值"],
    "推理/训练": ["inference", "推理", "training", "训练", "reasoning"],
}
