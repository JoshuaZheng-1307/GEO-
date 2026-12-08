"""SEO 监测服务：传统搜索引擎可发现性体检（GEO 报告的额外模块）。

与 GEM 评分完全独立的两套指标体系：
  - GEM 五维衡量"AI 引擎可见度"
  - SEO 四组 25 项衡量"搜索引擎可发现性 + 技术健康度"
数据来自同一次 Playwright 抓取（复用 PageFeatures 缓存，零额外抓取），
robots.txt / sitemap.xml 用轻量 HTTP 请求补采。

只做可验证的技术检查，不预测排名、不做主观评价。
"""
import hashlib
import json
import re
from datetime import datetime
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from app.config import settings

SEO_CACHE_PREFIX = "geo:seofiles:"

# (id, 分组, 检查项, 权重, 期望) —— 总分 100 = 4 组 × 25
CHECKS = [
    # ---- 可索引性 25 ----
    ("https", "crawl", "启用 HTTPS", 4, "https://"),
    ("robots_exists", "crawl", "robots.txt 可访问", 5, "HTTP 200"),
    ("robots_allow", "crawl", "robots.txt 未禁止全站抓取", 4, "无 Disallow: /"),
    ("sitemap_exists", "crawl", "sitemap.xml 可访问", 5, "HTTP 200"),
    ("sitemap_declared", "crawl", "robots.txt 中声明 Sitemap", 3, "含 Sitemap: 指令"),
    ("noindex", "crawl", "页面未设置 noindex", 4, "无 noindex"),
    # ---- 元数据 25 ----
    ("title", "meta", "title 长度合适", 6, "10-60 字符"),
    ("description", "meta", "meta description 完整", 6, "50-160 字符"),
    ("og", "meta", "Open Graph 社交标签", 5, "≥ 4 个 og:* 标签"),
    ("lang", "meta", "html lang 语言声明", 4, "如 zh-CN"),
    ("favicon", "meta", "favicon 配置", 4, "link rel=icon"),
    # ---- 内容结构 25 ----
    ("h1", "content", "H1 唯一", 6, "恰好 1 个"),
    ("h2", "content", "H2 分层结构", 5, "≥ 2 个"),
    ("content_length", "content", "正文内容量", 6, "≥ 1500 字"),
    ("image_alt", "content", "图片 alt 覆盖率", 4, "≥ 80%"),
    ("internal_links", "content", "站内链接", 4, "≥ 5 个"),
    # ---- 技术/外链 25 ----
    ("canonical", "tech", "canonical 规范链接", 5, "link rel=canonical"),
    ("jsonld", "tech", "JSON-LD 结构化数据", 6, "≥ 1 组"),
    ("external_links", "tech", "外部链接引用", 5, "≥ 3 个"),
    ("page_size", "tech", "页面资源体积", 5, "< 3 MB"),
    ("ttfb", "tech", "首字节响应 TTFB", 4, "< 500 ms"),
]

GROUPS = {
    "crawl": "可索引性",
    "meta": "元数据",
    "content": "内容结构",
    "tech": "技术健康度",
}

FIXES = {
    "https": "全站启用 HTTPS 并将 HTTP 301 跳转至 HTTPS。",
    "robots_exists": "在网站根目录放置 robots.txt（即使内容只有 User-agent: * / Allow: /）。",
    "robots_allow": "删除 robots.txt 中的 Disallow: / 规则，否则搜索引擎与 AI 爬虫均无法抓取。",
    "sitemap_exists": "生成 sitemap.xml 并放到网站根目录，列出重要页面及更新时间。",
    "sitemap_declared": "在 robots.txt 末尾添加 Sitemap: https://你的域名/sitemap.xml。",
    "noindex": "移除页面中的 <meta name=\"robots\" content=\"noindex\"> 或响应头 X-Robots-Tag: noindex。",
    "title": "将 title 控制在 10-60 字符，前置核心关键词与品牌名。",
    "description": "补充 50-160 字符的 meta description，包含核心业务关键词。",
    "og": "补全 og:title / og:description / og:url / og:image 四个基础标签。",
    "lang": "在 <html> 标签上声明 lang=\"zh-CN\"。",
    "favicon": "添加 <link rel=\"icon\" href=\"/favicon.ico\">，提升搜索结果展示完整度。",
    "h1": "全页保留且仅保留一个 H1，与页面主题一致。",
    "h2": "按内容模块拆分为至少 2 个 H2 分节标题。",
    "content_length": "正文扩充至 1500 字以上，围绕核心关键词组织完整信息。",
    "image_alt": "为图片补充描述性 alt 属性，覆盖率至少 80%。",
    "internal_links": "增加至少 5 个指向站内相关页面的链接。",
    "canonical": "添加 <link rel=\"canonical\" href=\"页面规范地址\">，避免重复内容。",
    "jsonld": "接入 Organization / WebSite 等 JSON-LD 结构化数据（可用优化材料包直接生成）。",
    "external_links": "争取 3 个以上第三方站点外链引用（行业目录/合作伙伴/媒体报道）。",
    "page_size": "压缩图片为 WebP、懒加载非首屏资源，将页面体积控制在 3 MB 内。",
    "ttfb": "启用 CDN/页面缓存、优化后端响应，将 TTFB 控制在 500ms 内。",
}


def _fetch_file(url: str):
    """轻量抓取 robots.txt / sitemap.xml（与页面同源，5s 超时）。"""
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    cache_key = SEO_CACHE_PREFIX + hashlib.md5(base.encode()).hexdigest()
    cached = _redis().get(cache_key)
    if cached:
        return json.loads(cached)

    out = {}
    for name in ("robots.txt", "sitemap.xml"):
        try:
            req = Request(f"{base}/{name}", headers={"User-Agent": settings.USER_AGENT})
            with urlopen(req, timeout=5) as resp:
                body = resp.read(200_000).decode("utf-8", "ignore")
                out[name] = {"ok": resp.status == 200,
                             "text": body[:4000], "status": resp.status}
        except Exception as exc:  # noqa: BLE001
            out[name] = {"ok": False, "text": "", "error": str(exc)[:120]}
    _redis().set(cache_key, json.dumps(out), ex=settings.SEARCH_CACHE_TTL)
    return out


def _redis():
    import redis
    return redis.from_url(settings.REDIS_URL, decode_responses=True)


def build_seo_result(url: str, features, perf: dict) -> dict:
    """基于已抓取的 PageFeatures + perf 生成 SEO 体检结果。"""
    files = _fetch_file(url)
    robots = files.get("robots.txt", {})
    sitemap = files.get("sitemap.xml", {})
    robots_text = robots.get("text", "") or ""

    robots_blocked = bool(re.search(
        r"^\s*Disallow\s*:\s*/\s*$", robots_text, re.I | re.M))
    sitemap_declared = bool(re.search(r"^\s*Sitemap\s*:", robots_text, re.I | re.M))

    resources = perf.get("resources") or {}
    ttfb = perf.get("ttfb_ms")
    img_total, img_alt = features.image_count, features.image_with_alt
    alt_rate = (img_alt / img_total * 100) if img_total else 0  # 无图视为达标
    tlen = len(features.title or "")
    dlen = len(features.meta_description or "")
    noindex = "noindex" in (features.meta_robots or "").lower()

    results = {
        "https": (features.is_https, "是" if features.is_https else "否"),
        "robots_exists": (robots.get("ok", False), f"HTTP {robots.get('status', '—')}"),
        "robots_allow": (not robots_blocked, "禁止全站" if robots_blocked else "允许"),
        "sitemap_exists": (sitemap.get("ok", False), f"HTTP {sitemap.get('status', '—')}"),
        "sitemap_declared": (sitemap_declared, "已声明" if sitemap_declared else "未声明"),
        "noindex": (not noindex, "noindex" if noindex else "正常"),
        "title": (10 <= tlen <= 60, f"{tlen} 字符"),
        "description": (50 <= dlen <= 160, f"{dlen} 字符"),
        "og": (features.og_tags >= 4, f"{features.og_tags} 个"),
        "lang": (bool(features.lang), features.lang or "未声明"),
        "favicon": (features.has_favicon, "已配置" if features.has_favicon else "缺失"),
        "h1": (len(features.h1_list) == 1, f"{len(features.h1_list)} 个"),
        "h2": (features.h2_count >= 2, f"{features.h2_count} 个"),
        "content_length": (features.text_length >= 1500, f"{features.text_length} 字"),
        "image_alt": (img_total == 0 or alt_rate >= 80, f"{alt_rate:.0f}%"),
        "internal_links": (features.internal_links >= 5, f"{features.internal_links} 个"),
        "canonical": (bool(features.canonical), "已配置" if features.canonical else "缺失"),
        "jsonld": (features.jsonld_count >= 1, f"{features.jsonld_count} 组"),
        "external_links": (features.external_links >= 3, f"{features.external_links} 个"),
        "page_size": ((resources.get("page_size_mb") or 0) < 3,
                      f"{resources.get('page_size_mb') or 0} MB"),
        "ttfb": (ttfb is not None and ttfb < 500,
                 f"{int(ttfb)} ms" if ttfb is not None else "未测到"),
    }

    checks = []
    for cid, group, label, weight, expect in CHECKS:
        passed, actual = results[cid]
        checks.append({
            "id": cid, "group": group, "label": label, "weight": weight,
            "expected": expect, "actual": actual,
            "passed": bool(passed),
            "fix": "" if passed else FIXES[cid],
        })

    group_rows = []
    for gcode, gname in GROUPS.items():
        items = [c for c in checks if c["group"] == gcode]
        earned = sum(c["weight"] for c in items if c["passed"])
        total = sum(c["weight"] for c in items)
        group_rows.append({
            "code": gcode, "name": gname, "score": round(earned / total * 100, 1),
            "earned": earned, "total": total,
            "passed": sum(1 for c in items if c["passed"]), "count": len(items),
        })

    score = round(sum(c["weight"] for c in checks if c["passed"]) /
                  sum(c["weight"] for c in checks) * 100, 1)
    grade = "A" if score >= 80 else "B" if score >= 65 else "C" if score >= 50 else "D"

    return {
        "url": url,
        "score": score,
        "grade": grade,
        "groups": group_rows,
        "checks": checks,
        "summary": {
            "passed": sum(1 for c in checks if c["passed"]),
            "failed": sum(1 for c in checks if not c["passed"]),
            "total": len(checks),
        },
        "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "disclaimer": "SEO 体检基于单次公开页面抓取与标准技术检查项，"
                      "不代表搜索引擎排名结果；robots.txt / sitemap.xml 状态以抓取时刻为准。",
    }
