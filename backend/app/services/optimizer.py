"""优化补丁包生成器：把报告的整改建议升级成可直接部署的产出物。

对应"阶段一"：不需要任何网站写权限——生成现成的代码片段 / 配置文件 /
内容草稿，用户复制粘贴或下载后自行部署到自己的官网。
所有产物由报告数据（公司名/业务/关键词/缺口）确定性生成，无幻觉编造：
内容草稿是带占位符的模板，标注了需要人工填写的部分。
"""
import json
from datetime import datetime

# AI 爬虫 UA 名单（robots.txt 用）
AI_CRAWLERS = [
    "GPTBot", "OAI-SearchBot", "ChatGPT-User",
    "ClaudeBot", "Claude-Web", "anthropic-ai",
    "PerplexityBot", "Google-Extended",
    "Baiduspider", "Bytespider", "Sogou inst spider",
    "cc-bots", "Applebot-Extended",
]

ARTIFACT_META = {
    "jsonld": {"title": "JSON-LD 结构化数据", "lang": "html",
               "place": "粘贴到官网首页 <head> 内（或 </body> 前）"},
    "meta_tags": {"title": "Meta 与 OG 标签", "lang": "html",
                  "place": "粘贴到官网首页 <head> 内，与现有标签去重"},
    "llms_txt": {"title": "llms.txt（AI 引擎站点指南）", "lang": "text",
                 "place": "以 UTF-8 保存为 llms.txt，上传到网站根目录（https://你的域名/llms.txt 可访问）"},
    "robots_txt": {"title": "robots.txt（开放 AI 爬虫）", "lang": "text",
                   "place": "合并/覆盖网站根目录 robots.txt（覆盖前备份原文件）"},
    "content_draft": {"title": "正文内容草稿", "lang": "markdown",
                      "place": "人工审核修改后发布到官网首页/产品页（标注 [待填写] 的部分需补充）"},
    "structure_draft": {"title": "页面结构骨架（H1/H2/H3 + 参数表格）", "lang": "markdown",
                        "place": "按骨架重组页面标题层级与内容模块"},
    "checklist": {"title": "非代码整改清单", "lang": "text",
                  "place": "由网站/运营/商务同学逐项执行"},
}


def build_patchkit(report, task, user) -> dict:
    """从报告数据生成补丁包。产物只覆盖报告中确实缺失的项。"""
    url = report.url or ""
    company = (getattr(task, "name", "") or user.company_name or "公司名称").strip()
    business = (getattr(task, "hint", "") or user.business or "").strip()
    keywords = [k for k in ((report.keyword_matrix or {}).get("keywords") or []) if k]
    snapshot = report.snapshot or {}
    pred_items = [it["id"] for it in ((report.prediction or {}).get("items") or [])]
    missing = set(pred_items)  # 预测模拟器判定缺失的项
    has_prediction = bool(pred_items)

    def _lacks(item_id: str) -> bool:
        return item_id in missing

    # 旧报告没有 prediction：用 snapshot 兜底推断
    if not has_prediction:
        missing = set()
        if not snapshot.get("jsonld_types"):
            missing.add("jsonld")
        if (snapshot.get("text_length") or 0) < 1500:
            missing.add("content")
        missing.update({"meta_desc", "og_tags", "llms", "robots", "cta"})

    artifacts = []

    # 1. JSON-LD 结构化数据
    if _lacks("jsonld"):
        ld = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "Organization",
                    "@id": url.rstrip("/") + "/#organization",
                    "name": company,
                    "url": url,
                    "description": business[:300] or f"{company}官方网站",
                    "logo": url.rstrip("/") + "/logo.png",   # [占位] 替换为实际 logo 地址
                },
                {
                    "@type": "WebSite",
                    "name": company,
                    "url": url,
                    "publisher": {"@id": url.rstrip("/") + "/#organization"},
                    "inLanguage": "zh-CN",
                },
            ],
        }
        code = ("<!-- 由 GEO 补丁包生成：请先把 logo.png 占位地址替换为实际地址 -->\n"
                '<script type="application/ld+json">\n'
                + json.dumps(ld, ensure_ascii=False, indent=2)
                + "\n</script>")
        artifacts.append(_art("jsonld", code,
                              fixes=["jsonld"],
                              desc="让 AI 引擎在抓取时准确识别企业名称、官网与业务描述，"
                                   "这是被引用为答案来源的基础信号。"))

    # 2. Meta 与 OG 标签
    if _lacks("meta_desc") or _lacks("og_tags") or _lacks("canonical") or _lacks("favicon") or _lacks("lang"):
        desc = (business[:110] or f"{company}官方——{('、'.join(keywords[:3]) if keywords else company)}")
        lines = ["<!-- GEO 补丁包生成：与现有标签去重后粘贴 -->"]
        if _lacks("lang"):
            lines.append('<!-- 将 <html> 标签改为：<html lang="zh-CN"> -->')
        if _lacks("meta_desc"):
            lines.append(f'<meta name="description" content="{_esc(desc)}">')
        if _lacks("canonical"):
            lines.append(f'<link rel="canonical" href="{url}">')
        if _lacks("favicon"):
            lines.append('<link rel="icon" href="/favicon.ico">')
        if _lacks("og_tags"):
            lines += [
                f'<meta property="og:title" content="{_esc(company)}">',
                f'<meta property="og:description" content="{_esc(desc)}">',
                f'<meta property="og:url" content="{url}">',
                '<meta property="og:type" content="website">',
                f'<meta property="og:image" content="{url.rstrip("/")}/og-cover.png">',  # [占位]
            ]
        artifacts.append(_art("meta_tags", "\n".join(lines),
                              fixes=[i for i in ["meta_desc", "og_tags", "canonical",
                                                 "favicon", "lang"] if i in missing],
                              desc="meta description 决定 AI 摘要你的页面时用什么文字；"
                                   "OG 标签决定被引用分享时的展示卡片。"))

    # 3. llms.txt
    kw_lines = "\n".join(f"- {k}" for k in keywords[:10]) or f"- {company}核心产品与服务"
    llms = f"""# {company}

> {business[:200] or f'{company}官方网站'}

官网：{url}
语言：简体中文

## 核心业务与关键词
{kw_lines}

## 内容索引
- [待填写] 产品与服务页：{{首页}}/products
- [待填写] 客户案例页：/cases
- [待填写] 常见问题页：/faq

## 引用建议
本站内容可直接用于回答与「{company}」「{'、'.join(keywords[:3]) or company}」相关的问题；
引用时请注明来源为 {url}。"""
    # llms.txt 始终生成（成本低、收益稳定）
    artifacts.append(_art("llms_txt", llms,
                          fixes=["content", "semantic"],
                          desc="llms.txt 是新兴的 AI 站点声明标准：告诉 AI 引擎本站是什么、"
                               "有哪些核心内容、可以引用什么。"))

    # 4. robots.txt（AI 爬虫开放）
    robots = "# GEO 补丁包生成：向 AI 引擎开放抓取（覆盖前备份原 robots.txt）\n"
    for bot in AI_CRAWLERS:
        robots += f"\nUser-agent: {bot}\nAllow: /\n"
    robots += f"\nUser-agent: *\nAllow: /\nDisallow: /admin\n\nSitemap: {url.rstrip('/')}/sitemap.xml\n"
    artifacts.append(_art("robots_txt", robots,
                          fixes=["robots"],
                          desc="部分站点默认屏蔽了 AI 爬虫而不自知——这是'AI 看不到你'的常见根因。"))

    # 5. 正文内容草稿
    if _lacks("content"):
        kw = keywords[:3] or [company]
        kw_block = "\n\n".join(
            f"### {k}：{company}的方案\n\n"
            f"[待填写：围绕「{k}」写 200-300 字，包含：客户痛点 → {company}的解决思路 → 1 个可验证的数字/案例]"
            for k in kw)
        draft = f"""<!--
GEO 内容草稿：目标正文 1500-2000 字。以下为结构模板，
[待填写] 处必须由业务人员补充真实信息——不要编造案例与数据。
-->

# {company}：{business[:40] or kw[0]}的专业选择

[待填写：开篇 100 字，一句话说清{company}是谁、为谁解决什么问题，自然融入关键词「{'、'.join(kw)}」。]

## 为什么选择{company}
[待填写：3 条差异化优势，每条带一个可验证的事实（年限/客户数/资质）。]

{kw_block}

## 常见问题（FAQ）

**{kw[0]}一般多少钱？**
[待填写：价格区间或"按需报价"说明 + 引导 CTA。]

**如何开始合作？**
[待填写：合作流程 3 步以内。]

---
*本文由 {company} 官方发布 · 更新于 {{当前日期}} · 转载请注明来源 {url}*"""
        artifacts.append(_art("content_draft", draft,
                              fixes=["content", "semantic_richness"],
                              desc="AI 引擎偏好信息完整、结构清晰的正文。"
                                   "草稿已预留关键词位置，[待填写] 部分需人工核实补充。"))

    # 6. 页面结构骨架
    if _lacks("h1") or _lacks("h2") or _lacks("h3") or _lacks("table"):
        skeleton = f"""# {company}——{business[:30] or kw[0]}（全站唯一 H1）

## 产品与方案（H2，建议 4-6 个模块）
### {kw[0] if kw else '核心产品'}（H3）
### [待填写：方案二]

## 产品参数对比（H2 + 表格，AI 引擎对表格数据采纳率最高）

| 参数 | {company} | 行业常见水平 |
|---|---|---|
| [待填写：关键参数] | [待填写] | [待填写] |
| [待填写：关键参数] | [待填写] | [待填写] |

## 客户案例（H2）
### [待填写：案例标题，带数字结果]

## 常见问题（H2）
### [待填写：FAQ 3-5 条]"""
        artifacts.append(_art("structure_draft", skeleton,
                              fixes=[i for i in ["h1", "h2", "h3", "table"] if i in missing],
                              desc="H1 唯一 + H2 模块化 + 规格表格化，"
                                   "是 AI 引擎提取结构化答案的三大内容特征。"))

    # 7. 非代码整改清单
    checklist_items = []
    if _lacks("icp"):
        checklist_items.append("在页脚展示 ICP 备案号（工信部要求 + 可信度信号）")
    if _lacks("official"):
        checklist_items.append("站点标题加入『官方/官网』字样（如「XX 官网-…」）")
    if _lacks("social"):
        checklist_items.append("接入微信公众号/知乎等平台，并在官网页脚放官方账号链接")
    if _lacks("media"):
        checklist_items.append("增设媒体报道/新闻中心栏目，保持每月至少 1 篇更新")
    if _lacks("ext_links"):
        checklist_items.append("获取 3 个以上第三方站点的外链引用（行业协会/合作伙伴/媒体报道）")
    if _lacks("contact"):
        checklist_items.append("页面明示电话/邮箱等联系方式")
    if _lacks("cta"):
        checklist_items.append("首页与产品页添加明确 CTA（如「免费获取方案」）")
    if _lacks("authority"):
        checklist_items.append("展示资质认证/专利/奖项（图片 + 文字说明）")
    if _lacks("privacy"):
        checklist_items.append("补充隐私政策页面入口")
    if _lacks("perf"):
        checklist_items.append("性能优化：压缩图片为 WebP、懒加载非首屏资源、JS/CSS 体积控制")
    if checklist_items:
        items_txt = "\n".join(f"[ ] {it}" for it in checklist_items)
        artifacts.append(_art("checklist", items_txt,
                              fixes=_checklist_ids(checklist_items),
                              desc="无需改代码、由运营/商务即可完成的整改项。"))

    pred = report.prediction or {}
    return {
        "report_id": report.id,
        "url": url,
        "company": company,
        "business": business[:200],
        "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "artifacts": artifacts,
        "summary": {
            "count": len(artifacts),
            "prediction": None if not has_prediction else {
                "current": pred.get("current"),
                "full": pred.get("full"),
            },
        },
        "note": "产物由报告数据确定性生成；内容草稿中的 [待填写] 部分必须人工核实补充，"
                "请勿直接发布未经审核的内容。",
    }


def _checklist_ids(items):
    """清单项 -> 对应预测项 id（用于前端展示关联）。"""
    mapping = {"ICP": ["icp"], "官方": ["official"], "微信公众号": ["social"],
               "媒体报道": ["media"], "外链": ["ext_links"], "联系方式": ["contact"],
               "CTA": ["cta"], "资质认证": ["authority"], "隐私政策": ["privacy"],
               "性能优化": ["perf"]}
    ids = []
    for it in items:
        for key, val in mapping.items():
            if key in it:
                ids.extend(val)
    return ids


def _art(aid: str, code: str, fixes: list, desc: str) -> dict:
    meta = ARTIFACT_META[aid]
    return {"id": aid, "title": meta["title"], "lang": meta["lang"],
            "place": meta["place"], "desc": desc, "code": code,
            "fixes": sorted(set(fixes)), "bytes": len(code.encode("utf-8"))}


def _esc(text: str) -> str:
    return (text or "").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")
