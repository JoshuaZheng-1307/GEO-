"""GEO 监测 Celery 任务：采集 -> 解析 -> 分析 -> 落库。

进度通过 Redis 发布（key: geo:progress:{task_id}），前端轮询获取。
"""
import json

import redis

from app.config import settings
from app.database import SessionLocal
from app.models import CompetitorCompare, MonitorReport, MonitorTask, SeoCheck, User
from app.services.analyzer import analyze
from app.services.auth import (AUTO_COMPETITOR_COST, COMPETITOR_COST, SEO_COST,
                               TASK_COST, charge_tokens)
from app.services.competitor import analyze_site_compact, discover_competitors, fetch_features
from app.services.seo import build_seo_result
from app.services.crawler import crawl_sync
from app.services.parser import parse_page
from app.services.site_profiler import profile_site
from app.tasks.celery_app import celery_app

redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)

STAGES = [
    (5, "queued", "任务已入队"),
    (12, "profiling", "分析官网：识别企业业务并自动生成关键词"),
    (25, "crawling", "Playwright 采集中：加载页面并测量 Core Web Vitals"),
    (45, "parsing", "解析页面结构（BeautifulSoup/lxml）"),
    (65, "analyzing", "计算 SHEEP 五维指标（pandas）"),
    (85, "saving", "生成报告并写入 PostgreSQL"),
    (100, "done", "监测完成"),
]


def _publish(task_id: int, percent: int, stage: str, message: str, status: str = "running"):
    payload = {"task_id": task_id, "status": status, "stage": stage,
               "percent": percent, "message": message}
    redis_client.set(f"geo:progress:{task_id}", json.dumps(payload), ex=3600)


@celery_app.task(bind=True, name="geo.run_monitor")
def run_monitor(self, task_id: int):
    db = SessionLocal()
    try:
        task = db.get(MonitorTask, task_id)
        if not task:
            _publish(task_id, 0, "failed", "任务不存在", "failed")
            return {"error": "task not found"}

        task.status = "running"
        db.commit()

        try:
            _pct, _stage, _msg = STAGES[1]
            _publish(task_id, _pct, _stage, _msg)

            # 0. 关键词：用户没给就自动分析官网生成（用户只看结果，不需要懂 GEO 关键词）
            keywords = list(task.keywords or [])
            site_text, scope_pages = "", 1
            try:
                prof = profile_site(task.url, hint=task.hint or "", include_corpus=True)
                site_text = prof.get("corpus", "")
                scope_pages = max(1, len(prof.get("pages_analyzed", [])))
                if not keywords:
                    keywords = [k["keyword"] for k in prof["keywords"]]
                    if keywords:
                        task.keywords = keywords      # 回写，任务列表可见
                        db.commit()
            except Exception as exc:  # noqa: BLE001 画像失败不阻断监测
                _publish(task_id, _pct, _stage,
                         f"官网分析失败，改用任务名作为关键词：{exc}"[:200])
            if not keywords:
                keywords = [task.name[:30]]

            # 1. 采集
            _pct, _stage, _msg = STAGES[2]
            _publish(task_id, _pct, _stage, _msg)
            crawled = crawl_sync(task.url)
            if crawled.errors and not crawled.html:
                raise RuntimeError(f"采集失败: {'; '.join(crawled.errors[:3])}")

            # 2. 解析
            _pct, _stage, _msg = STAGES[3]
            _publish(task_id, _pct, _stage, _msg)
            features = parse_page(crawled.html, crawled.final_url or task.url)

            # 3. 分析
            _pct, _stage, _msg = STAGES[4]
            _publish(task_id, _pct, _stage, _msg)
            engines = task.engines or settings.SIMULATED_ENGINES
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
            report_data = analyze(features, perf, keywords, engines,
                                  site_text=site_text, scope_pages=scope_pages)

            # 4. 落库
            _pct, _stage, _msg = STAGES[5]
            _publish(task_id, _pct, _stage, _msg)
            report = MonitorReport(
                task_id=task.id,
                url=report_data["url"],
                overall_score=report_data["overall_score"],
                grade=report_data["grade"],
                dimensions=report_data["dimensions"],
                core_metrics=report_data["core_metrics"],
                eeat=report_data.get("eeat"),
                prediction=report_data.get("prediction"),
                findings=report_data["findings"],
                performance=report_data["performance"],
                keyword_matrix=report_data["keyword_matrix"],
                suggestions=report_data["suggestions"],
                snapshot=report_data["snapshot"],
                signature=report_data["signature"],
            )
            db.add(report)
            task.status = "done"
            task.last_message = (
                f"综合评分 {report_data['overall_score']}/100（{report_data['grade_label']}），"
                f"最强维度 {report_data['findings']['strongest']['dimension']}，"
                f"最弱维度 {report_data['findings']['weakest']['dimension']}")
            db.commit()

            _pct, _stage, _msg = STAGES[6]
            _publish(task_id, _pct, _stage, _msg, status="done")
            return {"report_id": report.id, "overall_score": report_data["overall_score"]}

        except Exception as exc:  # noqa: BLE001
            db.rollback()
            task = db.get(MonitorTask, task_id)
            task.status = "failed"
            task.last_message = str(exc)[:500]
            # 计费保障：任务失败退还预扣的 token（admin 无额度概念，不退）
            if task.user_id:
                owner = db.get(User, task.user_id)
                if owner and owner.role != "admin":
                    charge_tokens(db, owner, TASK_COST, "refund",
                                  note=f"任务「{task.name[:60]}」失败退款", task_id=task.id)
            db.commit()
            _publish(task_id, 100, "failed", str(exc)[:200], status="failed")
            raise

    finally:
        db.close()


# ---------------------------------------------------------------------------
# SEO 附加体检：复用竞品抓取缓存（零额外页面抓取），补采 robots/sitemap
# ---------------------------------------------------------------------------
SEO_PROGRESS_KEY = "geo:seo:{id}:progress"


def _seo_publish(check_id: int, percent: int, message: str, status: str = "running"):
    payload = {"id": check_id, "status": status,
               "percent": percent, "message": message}
    redis_client.set(SEO_PROGRESS_KEY.format(id=check_id),
                     json.dumps(payload), ex=7200)


def _fail_seo(check_id: int, message: str):
    db = SessionLocal()
    try:
        check = db.get(SeoCheck, check_id)
        if check and check.status not in ("done", "failed"):
            check.status = "failed"
            check.error = message[:500]
            if check.user_id:
                owner = db.get(User, check.user_id)
                if owner and owner.role != "admin":
                    charge_tokens(db, owner, SEO_COST, "refund",
                                  note=f"SEO 体检 #{check_id} 失败退款",
                                  task_id=check.report_id)
            db.commit()
        _seo_publish(check_id, 100, f"体检失败：{message}"[:200], status="failed")
    finally:
        db.close()


@celery_app.task(bind=True, name="geo.seo_check", max_retries=0)
def seo_check(self, check_id: int):
    """SEO 体检：抓取结果复用缓存，只补采 robots.txt / sitemap.xml。"""
    db = SessionLocal()
    try:
        check = db.get(SeoCheck, check_id)
        if not check:
            return {"error": "check not found"}
        report = db.get(MonitorReport, check.report_id)
        if not report:
            raise RuntimeError("报告不存在")
        _seo_publish(check_id, 20, "读取官网页面特征（复用监测缓存）…")
        features, perf = fetch_features(report.url)
        _seo_publish(check_id, 60, "检查 robots.txt / sitemap.xml 与 20 项 SEO 指标…")
        result = build_seo_result(report.url, features, perf)
        check.result = result
        check.status = "done"
        check.percent = 100
        check.message = "SEO 体检完成"
        db.commit()
        _seo_publish(check_id, 100, "SEO 体检完成", status="done")
        return {"check_id": check_id, "score": result["score"]}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _fail_seo(check_id, str(exc))
        raise
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 竞品对比：chord 架构
#   group(每站点一个子任务，带缓存/锁) -> callback(汇总落库)
#   单站失败不拖垮整体，汇总时该站标记 available=False。
# ---------------------------------------------------------------------------
COMPARE_RESULTS_KEY = "geo:compare:{id}:results"
COMPARE_PROGRESS_KEY = "geo:compare:{id}:progress"


def _compare_publish(compare_id: int, percent: int, message: str, status: str = "running"):
    payload = {"compare_id": compare_id, "status": status,
               "percent": percent, "message": message}
    redis_client.set(COMPARE_PROGRESS_KEY.format(id=compare_id),
                     json.dumps(payload), ex=7200)


def _fail_compare(compare_id: int, message: str):
    """对比任务失败收尾：置状态 + 按来源退款 + 发布进度。"""
    db = SessionLocal()
    try:
        compare = db.get(CompetitorCompare, compare_id)
        if compare and compare.status not in ("done", "failed"):
            compare.status = "failed"
            compare.error = message[:500]
            refund = AUTO_COMPETITOR_COST if compare.source == "auto" else COMPETITOR_COST
            if compare.user_id:
                owner = db.get(User, compare.user_id)
                if owner and owner.role != "admin":
                    charge_tokens(db, owner, refund, "refund",
                                  note=f"竞品对比 #{compare_id} 失败退款",
                                  task_id=compare.report_id)
            db.commit()
        _compare_publish(compare_id, 100, f"对比失败：{message}"[:200], status="failed")
    finally:
        db.close()


@celery_app.task(bind=True, name="geo.competitor_one", max_retries=0)
def competitor_one(self, compare_id: int, url: str, index: int, total: int,
                   keywords: list, engines: list):
    """单个竞品站点的抓取 + 量化（带 Redis 缓存，TTL 6h）。"""
    _compare_publish(compare_id, 10 + int(index / max(total, 1) * 80),
                     f"正在分析竞品 {index + 1}/{total}：{url}")
    result = {"url": url, "available": False, "error": "",
              "name": url, "overall_score": None, "grade": "", "eeat_overall": None,
              "recognition_rate": None, "dimensions": {}, "vitals": {},
              "text_length": 0, "jsonld_count": 0, "page_size_mb": None}
    try:
        result = analyze_site_compact(url, keywords, engines)
    except Exception as exc:  # noqa: BLE001 —— 单站失败只记录，不影响其它站
        result["error"] = str(exc)[:200]
    redis_client.rpush(COMPARE_RESULTS_KEY.format(id=compare_id), json.dumps(result))
    redis_client.expire(COMPARE_RESULTS_KEY.format(id=compare_id), 7200)
    return result["url"]


@celery_app.task(bind=True, name="geo.competitor_final", max_retries=0)
def competitor_final(self, compare_id: int):
    """汇总：读取所有单站结果 + 我方报告，生成对比 JSON 落库。"""
    db = SessionLocal()
    try:
        compare = db.get(CompetitorCompare, compare_id)
        if not compare:
            return {"error": "compare not found"}
        _compare_publish(compare_id, 95, "汇总对比结果…")

        rows = []
        n = redis_client.llen(COMPARE_RESULTS_KEY.format(id=compare_id))
        for i in range(n):
            raw = redis_client.lindex(COMPARE_RESULTS_KEY.format(id=compare_id), i)
            if raw:
                rows.append(json.loads(raw))
        if not rows:
            raise RuntimeError("所有竞品站点分析均失败")

        result = {
            "mine": compare.my_summary,
            "rows": rows,
            "verdict": _verdict(compare.my_summary, rows),
            "analysis": _build_analysis(compare.my_summary, rows),
        }
        compare.competitors = result
        compare.status = "done"
        compare.percent = 100
        compare.message = "对比完成"
        db.commit()
        _compare_publish(compare_id, 100, "对比完成", status="done")
        return {"compare_id": compare_id, "rows": len(rows)}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _fail_compare(compare_id, str(exc))
        raise
    finally:
        db.close()


def _verdict(mine: dict, rows: list) -> dict:
    """生成对比结论：领先/落后维度统计 + 差距最大的维度。"""
    if not mine or not mine.get("dimensions") or not rows:
        return {"lead": 0, "behind": 0, "biggest_gap": None}
    lead = behind = 0
    gap_by_dim = {}
    for code, my_score in (mine.get("dimensions") or {}).items():
        others = [r["dimensions"].get(code) for r in rows
                  if r.get("available") and r.get("dimensions", {}).get(code) is not None]
        if not others:
            continue
        avg = sum(others) / len(others)
        gap_by_dim[code] = round(my_score - avg, 1)
        if my_score >= avg:
            lead += 1
        else:
            behind += 1
    biggest = min(gap_by_dim.items(), key=lambda kv: kv[1]) if gap_by_dim else None
    return {
        "lead": lead,
        "behind": behind,
        "biggest_gap": {"dim": biggest[0], "gap": biggest[1]} if biggest else None,
        "dim_gaps": gap_by_dim,
    }


def dispatch_competitor_compare(compare_id: int, urls: list, keywords: list, engines: list):
    """入口：group(单站任务) -> chord(汇总)。单站并行调度，solo pool 下顺序执行也无碍。"""
    from celery import chord, group

    total = len(urls)
    header = group(
        competitor_one.s(compare_id, url, i, total, keywords, engines)
        for i, url in enumerate(urls)
    )
    chord(header)(competitor_final.si(compare_id))


# ---------------------------------------------------------------------------
# AI 自动发现竞品：检索同类产品 TOP5 -> 自动量化 -> 优势/不足分析
# ---------------------------------------------------------------------------
@celery_app.task(bind=True, name="geo.auto_compare", max_retries=0)
def auto_compare(self, compare_id: int, my_url: str, keywords: list, engines: list):
    """第一步：向搜索引擎检索同类产品官网；第二步：复用 chord 流水线量化对比。"""
    _compare_publish(compare_id, 6, "正在检索同类产品（AI 排行数据源：搜索索引）…")
    try:
        urls = discover_competitors(my_url, keywords,
                                    limit=settings.AUTO_COMPETITOR_LIMIT)
    except Exception as exc:  # noqa: BLE001
        _fail_compare(compare_id, f"竞品检索失败：{exc}")
        return {"error": str(exc)}
    if not urls:
        _fail_compare(compare_id,
                      "未在搜索结果中发现同类产品官网（关键词过泛或行业过冷），token 已退回")
        return {"error": "no competitors found"}

    _compare_publish(compare_id, 15,
                     f"已发现 {len(urls)} 个同类产品：{'、'.join(u.split('//')[-1] for u in urls[:3])} 等，开始量化分析…")
    dispatch_competitor_compare(compare_id, urls, keywords, engines)


def _build_analysis(mine: dict, rows: list) -> dict:
    """优势/不足分析：只做可验证的事实陈述（分数差、信号有无），不做评价性措辞。

    advantages：竞品哪里比我方强（分数差距 + 可验证信号事实）
    my_gaps   ：我方落后维度 -> 对应整改建议（复用评分模型的建议库）
    """
    from app.services.analyzer import DIMENSION_META, SUGGESTION_TEMPLATES

    avail = [r for r in rows if r.get("available") and r.get("dimensions")]
    if not mine or not (mine.get("dimensions") or {}).get("S") or not avail:
        return {"advantages": [], "my_gaps": [], "best_in_class": {}}

    my_dims = mine.get("dimensions") or {}
    advantages, best_in_class = [], {}
    for code in my_dims:
        better = [r for r in avail
                  if (r["dimensions"].get(code) or 0) > my_dims.get(code, 0)]
        if not better:
            continue
        top = max(better, key=lambda r: r["dimensions"][code])
        gap = round(top["dimensions"][code] - my_dims.get(code, 0), 1)
        best_in_class[code] = {
            "url": top["url"], "name": top.get("name") or top["url"],
            "score": top["dimensions"][code], "gap": gap,
        }
        if gap >= 3:  # 差距太小不值一提
            advantages.append({
                "url": top["url"], "name": top.get("name") or top["url"],
                "dim": code, "gap": gap,
                "text": f"{(top.get('name') or top['url'])[:40]} 在"
                        f"{DIMENSION_META[code]['name']}维度领先你 {gap} 分",
            })

    # 可验证的信号事实（只用数字与有无，不用形容词）
    my_text = mine.get("text_length") or 0
    my_jsonld = mine.get("jsonld_count") or 0
    for r in avail:
        facts = []
        r_text, r_jsonld = r.get("text_length") or 0, r.get("jsonld_count") or 0
        if r_text > my_text * 1.3 and r_text > 500:
            facts.append(f"正文内容量 {r_text} 字（你 {my_text} 字）")
        if r_jsonld > my_jsonld:
            facts.append(f"已接入 {r_jsonld} 组 JSON-LD 结构化数据（你 {my_jsonld} 组）")
        if (r.get("recognition_rate") or 0) > (mine.get("recognition_rate") or 0) + 5:
            facts.append(f"关键词 AI 识别率 {r['recognition_rate']}%"
                         f"（你 {mine.get('recognition_rate')}%）")
        if facts:
            advantages.append({
                "url": r["url"], "name": r.get("name") or r["url"], "dim": None,
                "gap": None,
                "text": f"{(r.get('name') or r['url'])[:40]}：" + "；".join(facts),
            })

    # 我方不足 -> 建议（取差距最大的前 3 维）
    verdict = _verdict(mine, rows)
    dim_gaps = verdict.get("dim_gaps") or {}
    worst = sorted(dim_gaps.items(), key=lambda kv: kv[1])[:3]
    my_gaps = [{
        "dim": code,
        "gap": round(gap, 1),
        "name": DIMENSION_META[code]["name"],
        "suggestion": SUGGESTION_TEMPLATES.get(code, ""),
    } for code, gap in worst if gap < 0]

    return {"advantages": advantages[:8], "my_gaps": my_gaps,
            "best_in_class": best_in_class}
