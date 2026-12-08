"""预测提升模拟器：按 GEM 评分公式逐项模拟"采纳某整改项后的分数变化"。

与拍脑袋的"画饼"不同，这里的每一分都有出处：
  复制当前页面特征 → 应用整改项（如补 JSON-LD）→ 用 analyze() 同一套
  评分函数重算五维 → 加权出新综合分 → 差值即该项收益。
同一套代码、同一套权重，预测 = 公式的确定性推演。

输出三档：
  current     当前分
  quick_wins  全部采纳"低工作量"项后的分数
  full        全部采纳所有可执行项后的分数（上限，仍受其余不可模拟项约束）
"""
import copy


def _analyzer():
    """延迟导入评分函数，避免 analyzer <-> prediction 循环依赖。"""
    from app.services import analyzer as a
    return a


def _fixes():
    """可模拟的整改项清单：check(原特征) 判断是否缺失，apply(副本) 模拟修复。"""

    def fix(fid, dim, title, effort, check, apply):
        return {"id": fid, "dim": dim, "title": title, "effort": effort,
                "check": check, "apply": apply}

    return [
        fix("meta_desc", "S", "补充 meta description", "low",
            lambda f: not f.meta_description,
            lambda f: setattr(f, "meta_description", "企业业务与核心产品概述（模拟修复）")),
        fix("og_tags", "S", "补全 OG 分享标签", "low",
            lambda f: f.og_tags < 4,
            lambda f: setattr(f, "og_tags", 4)),
        fix("lang", "S", "声明页面语言（html lang）", "low",
            lambda f: not f.lang,
            lambda f: setattr(f, "lang", "zh-CN")),
        fix("favicon", "S", "添加站点 favicon", "low",
            lambda f: not f.has_favicon,
            lambda f: setattr(f, "has_favicon", True)),
        fix("canonical", "S", "声明 canonical 规范链接", "low",
            lambda f: not f.canonical,
            lambda f: setattr(f, "canonical", f.url)),
        fix("icp", "H", "展示 ICP 备案号", "low",
            lambda f: not f.has_icp,
            lambda f: setattr(f, "has_icp", True)),
        fix("official", "H", "标题加『官方/官网』标识", "low",
            lambda f: not f.official_in_title,
            lambda f: setattr(f, "official_in_title", True)),
        fix("privacy", "H", "增加隐私政策入口", "low",
            lambda f: not f.has_privacy_policy,
            lambda f: setattr(f, "has_privacy_policy", True)),
        fix("authority", "H", "展示资质认证/专利/奖项", "medium",
            lambda f: len(f.authority_hits) < 2,
            lambda f: setattr(f, "authority_hits", ["资质认证", "专利证书"])),
        fix("contact", "H", "补全联系方式（电话/邮箱）", "low",
            lambda f: not f.has_contact_info,
            lambda f: setattr(f, "has_contact_info", True)),
        fix("jsonld", "H", "接入 JSON-LD 结构化数据", "medium",
            lambda f: f.jsonld_count == 0,
            lambda f: setattr(f, "jsonld_count", 2)),
        fix("social", "E2", "接入微信公众号/知乎等平台", "medium",
            lambda f: len(f.social_platforms) < 2,
            lambda f: setattr(f, "social_platforms", ["微信公众号", "知乎"])),
        fix("media", "E2", "增设媒体报道/新闻中心", "medium",
            lambda f: not f.media_hits,
            lambda f: setattr(f, "media_hits", ["媒体报道"])),
        fix("ext_links", "E2", "补充第三方外链引用", "low",
            lambda f: f.external_links < 3,
            lambda f: setattr(f, "external_links", 3)),
        fix("content", "S", "扩充正文至 1500 字以上", "medium",
            lambda f: f.text_length < 1500,
            lambda f: setattr(f, "text_length", 1500)),
        fix("h1", "E1", "保持全站唯一 H1", "low",
            lambda f: len(f.h1_list) != 1,
            lambda f: setattr(f, "h1_list", ["（模拟修复后的唯一 H1）"])),
        fix("h2", "E1", "用 H2 划分内容模块（≥6 个）", "medium",
            lambda f: f.h2_count < 6,
            lambda f: setattr(f, "h2_count", 6)),
        fix("h3", "E1", "补充 H3 层级（≥8 个）", "medium",
            lambda f: f.h3_count < 8,
            lambda f: setattr(f, "h3_count", 8)),
        fix("table", "E1", "用表格呈现产品参数/规格", "medium",
            lambda f: f.table_count == 0,
            lambda f: setattr(f, "table_count", 2)),
        fix("cta", "P", "增设明确 CTA（咨询/获取方案）", "low",
            lambda f: len(f.cta_hits) < 2,
            lambda f: setattr(f, "cta_hits", ["立即咨询", "免费获取方案"])),
    ]


def build_prediction(f, crawl_perf, recognition_rate: float, engines: list,
                     current_overall: float) -> dict:
    """生成预测数据：单项收益 + 三档分数。所有分值均为评分公式的确定性推演。"""
    a = _analyzer()

    def overall_of(f2, perf=None):
        perf = perf or crawl_perf
        vitals = a._vitals_grade_score(perf.get("ttfb_ms"), perf.get("fcp_ms"), perf.get("lcp_ms"))
        sub = {
            "S": a._score_semantic(f2, recognition_rate),
            "H": a._score_credibility(f2),
            "E1": a._score_evidence(f2),
            "E2": a._score_ecosystem(f2, recognition_rate, engines),
        }
        sub["P"] = a._score_performance(f2, vitals, sub["S"]["content_quality"],
                                         sub["E1"]["structure_quality"])
        # 与 analyze() 一致：先子指标加权平均（每维 0-100），再按维度权重加权
        dim_scores = {
            d: sum(sub[d][m] * w for m, w in a.SUBMETRIC_WEIGHTS[d].items()) /
               sum(a.SUBMETRIC_WEIGHTS[d].values())
            for d in sub
        }
        return round(sum(dim_scores[d] * w for d, w in a.DIMENSION_WEIGHTS.items()) /
                     sum(a.DIMENSION_WEIGHTS.values()), 1)

    items = []
    for fx in _fixes():
        if fx["id"] == "perf":
            continue  # 性能项单独处理（修改的是 perf 而不是页面特征）
        try:
            if fx["check"](f):
                f2 = copy.deepcopy(f)
                fx["apply"](f2)
                gain = round(overall_of(f2) - current_overall, 1)
                if gain > 0.05:
                    items.append({"id": fx["id"], "dim": fx["dim"], "title": fx["title"],
                                  "effort": fx["effort"], "gain": gain})
        except Exception:  # 单项模拟失败不阻断整体
            continue

    # 性能项：LCP/FCP/TTFB 未达标时，模拟优化到"良好"阈值
    perf2 = dict(crawl_perf)
    lcp, fcp, ttfb = crawl_perf.get("lcp_ms"), crawl_perf.get("fcp_ms"), crawl_perf.get("ttfb_ms")
    improved = False
    if lcp and lcp > 2600:
        perf2["lcp_ms"] = max(1800.0, lcp * 0.45); improved = True
    if fcp and fcp > 2000:
        perf2["fcp_ms"] = max(1200.0, fcp * 0.6); improved = True
    if ttfb and ttfb > 300:
        perf2["ttfb_ms"] = 220.0; improved = True
    if improved:
        perf_gain = round(overall_of(copy.deepcopy(f), perf2) - current_overall, 1)
        if perf_gain > 0.05:
            items.append({"id": "perf", "dim": "P", "title": "压缩资源体积优化 Core Web Vitals",
                          "effort": "high", "gain": perf_gain})

    items.sort(key=lambda x: -x["gain"])

    # 三档分数：低工作量项 / 全部项（逐项叠加在同一副本上，避免重复计分）
    def combined(only_effort=None, include_perf=False):
        f2 = copy.deepcopy(f)
        perf2 = dict(crawl_perf)
        for fx in _fixes():
            if only_effort and fx["effort"] != only_effort:
                continue
            try:
                if fx["check"](f2):  # 在累计副本上判断，避免重复加同一信号
                    fx["apply"](f2)
            except Exception:
                continue
        if include_perf:
            lcp, fcp2, ttfb = perf2.get("lcp_ms"), perf2.get("fcp_ms"), perf2.get("ttfb_ms")
            if lcp and lcp > 2600: perf2["lcp_ms"] = max(1800.0, lcp * 0.45)
            if fcp2 and fcp2 > 2000: perf2["fcp_ms"] = max(1200.0, fcp2 * 0.6)
            if ttfb and ttfb > 300: perf2["ttfb_ms"] = 220.0
        return overall_of(f2, perf2)

    quick_wins = combined(only_effort="low")
    full = combined(include_perf=True)

    return {
        "current": current_overall,
        "quick_wins": max(current_overall, quick_wins),
        "full": max(quick_wins, full),
        "items": items,
        "disclaimer": "预测基于 GEM 评分模型的确定性推演（与报告同一套评分公式），"
                      "仅代表模型内分数变化，不构成对 AI 引擎实际排名的承诺。",
    }
