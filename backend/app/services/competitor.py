"""竞品对比服务：URL 级抓取缓存 + 分布式锁 + 站点量化摘要。

设计要点：
  - 缓存的是"解析后的 PageFeatures + 性能数据"而不是原始 HTML：
    一份缓存可同时喂关键词识别、五维评分、EEAT，且体积小。
  - TTL 默认 6 小时（GEO_COMPETITOR_CACHE_TTL），同站点短期复测零成本。
  - 分布式锁避免同一 URL 并发重复抓取（SETNX + EX）。
"""
import hashlib
import json
from dataclasses import asdict
from urllib.parse import urlparse

import redis

from app.config import settings
from app.services.crawler import crawl_sync
from app.services.parser import PageFeatures, parse_page

redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)

CACHE_PREFIX = "geo:compfeat:"
LOCK_PREFIX = "geo:compcrawl:"


def _cache_key(url: str) -> str:
    return CACHE_PREFIX + hashlib.md5(url.strip().lower().encode()).hexdigest()


def analyze_site_compact(url: str, keywords: list, engines: list,
                         site_text: str = "") -> dict:
    """抓取（带缓存/锁）并返回单个站点的量化摘要——与主报告同一套评分管线。

    keywords / engines 与我方报告保持一致：同样的关键词在竞品站点上
    命中率天然更低，这正是"AI 可见度差距"的直观体现。
    返回 {available, error, features..., perf, report_compact}。
    """
    from app.services.analyzer import analyze  # 局部导入避免循环依赖

    key = _cache_key(url)
    cached = redis_client.get(key)
    if cached:
        payload = json.loads(cached)
        features = PageFeatures(**payload["features"])
        perf = payload["perf"]
        report = analyze(features, perf, keywords, engines, site_text=site_text)
        return _compact(url, features, perf, report)

    lock = LOCK_PREFIX + hashlib.md5(url.strip().lower().encode()).hexdigest()
    got_lock = redis_client.set(lock, "1", nx=True, ex=600)
    try:
        if not got_lock:
            # 别的进程正在抓同一 URL：短暂等待后读缓存
            for _ in range(30):
                cached = redis_client.get(key)
                if cached:
                    payload = json.loads(cached)
                    features = PageFeatures(**payload["features"])
                    return _compact(url, features, payload["perf"],
                                    analyze(features, payload["perf"], keywords,
                                            engines, site_text=site_text))
                import time
                time.sleep(2)
            raise RuntimeError("同一站点正在被其他任务分析，请稍后重试")

        crawled = crawl_sync(url)
        if crawled.errors and not crawled.html:
            raise RuntimeError(f"采集失败: {'; '.join(crawled.errors[:3])}")
        features = parse_page(crawled.html, crawled.final_url or url)
        perf = {
            "ttfb_ms": crawled.ttfb_ms, "fcp_ms": crawled.fcp_ms, "lcp_ms": crawled.lcp_ms,
            "resources": {
                "request_count": crawled.request_count,
                "page_size_mb": round(crawled.page_size_mb, 3),
                "js_size_kb": round(crawled.js_size_kb, 1),
                "css_size_kb": round(crawled.css_size_kb, 1),
                "image_size_mb": round(crawled.image_size_mb, 3),
            },
        }
        report = analyze(features, perf, keywords, engines, site_text=site_text)
        # 只缓存可序列化部分（不含报告——报告依赖关键词集，关键词不同结果不同）
        redis_client.set(key, json.dumps({"features": asdict(features), "perf": perf}),
                         ex=settings.COMPETITOR_CACHE_TTL)
        return _compact(url, features, perf, report)
    finally:
        try:
            redis_client.delete(lock)
        except Exception:
            pass


def _compact(url: str, features: PageFeatures, perf: dict, report: dict) -> dict:
    """压平为前端对比表需要的一行数据。"""
    return {
        "available": True,
        "error": "",
        "url": url,
        "name": (report.get("snapshot", {}).get("title") or url)[:80],
        "overall_score": report["overall_score"],
        "grade": report["grade"],
        "eeat_overall": (report.get("eeat") or {}).get("overall"),
        "recognition_rate": report["core_metrics"]["ai_recognition_rate"],
        "dimensions": {code: d["score"] for code, d in report["dimensions"].items()},
        "vitals": report["performance"]["vitals"],
        "text_length": features.text_length,
        "jsonld_count": features.jsonld_count,
        "page_size_mb": (perf.get("resources") or {}).get("page_size_mb"),
    }


# ---------------------------------------------------------------------------
# AI 自动发现竞品：搜索引擎检索同类产品官网
#
# AI 生成式引擎回答"某某产品哪些公司做得好"时的信息源就是搜索索引，
# 因此用搜索引擎检索结果作为"AI 排行"的数据源，方法论上站得住：
# 只取企业官网域名，过滤知乎/百科/电商等聚合平台。
# ---------------------------------------------------------------------------
SEARCH_CACHE_PREFIX = "geo:search:"

# 聚合平台/非竞品域名：AI 引擎引用它们，但它们不是"同类产品官网"
AGGREGATOR_HOSTS = {
    "baidu.com", "baike.baidu.com", "zhihu.com", "zhuanlan.zhihu.com",
    "weixin.qq.com", "qq.com", "weibo.com", "douyin.com", "bilibili.com",
    "xiaohongshu.com", "csdn.net", "jianshu.com", "wikipedia.org",
    "tieba.baidu.com", "163.com", "sohu.com", "sina.com.cn", "toutiao.com",
    "gov.cn", "edu.cn", "youtube.com", "github.com", "gitee.com",
    "taobao.com", "jd.com", "tmall.com", "pinduoduo.com", "amazon.com",
    "bing.com", "microsoft.com", "msn.com", "google.com", "facebook.com",
    "linkedin.com", "instagram.com", "x.com", "twitter.com", "36kr.com",
    "ele.me", "meituan.com", "alibaba.com", "aliyun.com",
}


def _search_cache_key(query: str) -> str:
    return SEARCH_CACHE_PREFIX + hashlib.md5(query.encode()).hexdigest()


def _bing_links(html: str) -> list:
    """从 Bing 结果页提取自然结果链接（含 /ck/a 跳转链接的解码）。"""
    import base64
    import re
    from urllib.parse import parse_qs, unquote, urlparse

    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "lxml")
    anchors = soup.select("li.b_algo h2 a[href]") or soup.select("li.b_algo a[href]")
    if not anchors:  # 无 b_algo 结构时的兜底
        anchors = [a for a in soup.find_all("a", href=True)
                   if a["href"].startswith("http") and "bing.com" not in a["href"]]
    links = []
    for a in anchors[:30]:
        href = a["href"]
        if "/ck/a" in href:  # Bing 跳转链接：真实地址在 u=a1<base64url> 参数里
            try:
                qs = parse_qs(urlparse(href).query)
                u = (qs.get("u") or [""])[0]
                if u.startswith("a1"):
                    href = base64.urlsafe_b64decode(
                        u[2:] + "=" * (-len(u[2:]) % 4)).decode("utf-8", "ignore")
            except Exception:
                continue
        m = re.search(r"https?://[^/\"']+", href)
        if not m:
            continue
        url = m.group(0).rstrip("/")
        if "bing.com" in url or "microsofttranslator" in url:
            continue
        links.append(url)
    return links


def _host_of(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def _search_query(query: str) -> list:
    """执行一次搜索（带缓存），返回候选 URL 列表。Bing 为主，DDG 兜底。"""
    cached = redis_client.get(_search_cache_key(query))
    if cached:
        return json.loads(cached)

    links = []
    try:
        from urllib.parse import quote_plus
        res = crawl_sync(f"https://www.bing.com/search?q={quote_plus(query)}&count=30&setlang=zh-CN")
        if res.html:
            links = _bing_links(res.html)
    except Exception:
        pass
    if not links:  # Bing 被拦时的兜底源
        try:
            from urllib.parse import quote_plus
            res = crawl_sync(f"https://html.duckduckgo.com/html/?q={quote_plus(query)}")
            if res.html:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(res.html, "lxml")
                links = [a["href"] for a in soup.select("a.result__a[href]")
                         if a["href"].startswith("http")]
        except Exception:
            pass

    if links:
        redis_client.set(_search_cache_key(query), json.dumps(links),
                         ex=settings.SEARCH_CACHE_TTL)
    return links


def discover_competitors(my_url: str, keywords: list, limit: int = 5,
                         max_queries: int = 3) -> list:
    """检索"关键词 + 同类产品/公司"并按出现频次与位置排序，返回 TOP N 官网。"""
    my_host = _host_of(my_url)
    queries = []
    for kw in (keywords or [])[:max_queries]:
        queries.append(f"{kw} 同类产品 公司 官网")
        queries.append(f"{kw} 品牌 推荐")
    queries = queries[: max_queries * 2]

    ranked = {}  # host -> {"url", "score", "name"}
    for q in queries:
        for pos, url in enumerate(_search_query(q)):
            host = _host_of(url)
            if not host or host == my_host or host in AGGREGATOR_HOSTS:
                continue
            if any(host.endswith("." + ag) or host == ag for ag in AGGREGATOR_HOSTS):
                continue
            rec = ranked.setdefault(host, {"url": url, "score": 0.0})
            rec["score"] += 1.0 / (pos + 1)  # 排位越靠前权重越高

    top = sorted(ranked.values(), key=lambda r: -r["score"])[:limit]
    return [r["url"] for r in top]
