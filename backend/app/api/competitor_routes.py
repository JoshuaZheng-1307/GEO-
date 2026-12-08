"""竞品对比路由：创建（预扣费）+ 进度/结果查询。"""
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import CompetitorCompare, MonitorReport, User
from app.schemas import CompetitorIn, CompetitorOut
from app.services.auth import (AUTO_COMPETITOR_COST, COMPETITOR_COST, charge_tokens,
                               ensure_can_run, get_current_user)
from app.tasks.geo_tasks import auto_compare, dispatch_competitor_compare

router = APIRouter(prefix="/api", tags=["competitor"])


def _report_access(report_id: int, db: Session, user: User) -> MonitorReport:
    """报告归属校验（owner 或 admin）。"""
    report = db.get(MonitorReport, report_id)
    if not report:
        raise HTTPException(404, "报告不存在")
    task = report.task
    if not task:
        raise HTTPException(404, "报告缺少关联任务")
    if user.role != "admin" and task.user_id != user.id:
        raise HTTPException(403, "无权操作该报告")
    return report


def _dispatch_fail(compare: CompetitorCompare, exc: Exception, user: User, cost: int, db: Session):
    """调度失败：退款 + 置失败态 + 503。"""
    compare.status = "failed"
    compare.error = f"队列不可用：{exc}"[:500]
    if user.role != "admin":
        charge_tokens(db, user, cost, "refund",
                      note=f"竞品对比 #{compare.id} 调度失败退款",
                      task_id=compare.report_id)
    db.commit()
    raise HTTPException(503, f"分析队列不可用，请确认 Redis 与 Celery 已启动：{exc}")


@router.post("/reports/{report_id}/competitors", response_model=CompetitorOut, status_code=201)
def create_compare(report_id: int, payload: CompetitorIn,
                   db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    """对我方报告发起竞品对比（手填 URL，预扣 token，失败自动退款）。"""
    report = _report_access(report_id, db, user)
    task = report.task

    # URL 清洗：去重、协议校验、排除自己
    my_host = urlparse(report.url).netloc.lower()
    seen, urls = set(), []
    for raw in payload.urls:
        u = (raw or "").strip()
        if not u.lower().startswith(("http://", "https://")):
            raise HTTPException(400, f"链接必须以 http:// 或 https:// 开头：{u}")
        host = urlparse(u).netloc.lower()
        if not host:
            raise HTTPException(400, f"无效链接：{u}")
        if host == my_host:
            raise HTTPException(400, f"{u} 与你的官网相同，无需对比")
        if host in seen:
            continue
        seen.add(host)
        urls.append(u)
    if not urls:
        raise HTTPException(400, "请至少提供一个有效的竞品官网")

    ensure_can_run(user, COMPETITOR_COST)
    if user.role != "admin":
        charge_tokens(db, user, -COMPETITOR_COST, "consume",
                      note=f"竞品对比（{len(urls)} 站）", task_id=task.id)

    keywords = (report.keyword_matrix or {}).get("keywords") or [task.name[:30]]
    engines = task.engines or settings.SIMULATED_ENGINES

    compare = CompetitorCompare(
        report_id=report.id,
        user_id=user.id,
        status="running",
        percent=5,
        source="manual",
        message="已提交到队列",
        my_summary={
            "url": report.url,
            "name": (report.snapshot or {}).get("title") or task.name,
            "is_mine": True,
            "overall_score": report.overall_score,
            "grade": report.grade,
            "eeat_overall": (report.eeat or {}).get("overall"),
            "recognition_rate": (report.core_metrics or {}).get("ai_recognition_rate"),
            "dimensions": {code: d["score"] for code, d in (report.dimensions or {}).items()},
            "vitals": (report.performance or {}).get("vitals", {}),
            "text_length": (report.snapshot or {}).get("text_length", 0),
            "jsonld_count": (report.snapshot or {}).get("jsonld_types") and
                            len(report.snapshot.get("jsonld_types", [])) or 0,
            "page_size_mb": ((report.performance or {}).get("resources") or {}).get("page_size_mb"),
        },
    )
    db.add(compare)
    db.commit()
    db.refresh(compare)

    try:
        dispatch_competitor_compare(compare.id, urls, keywords, engines)
    except Exception as exc:
        _dispatch_fail(compare, exc, user, COMPETITOR_COST, db)

    return CompetitorOut(id=compare.id, report_id=report.id, status=compare.status,
                         percent=compare.percent, message=compare.message,
                         source=compare.source, token_balance=user.token_balance)


@router.post("/reports/{report_id}/competitors/auto", response_model=CompetitorOut,
             status_code=201)
def create_auto_compare(report_id: int, db: Session = Depends(get_db),
                        user: User = Depends(get_current_user)):
    """AI 自动发现同类产品 TOP5 并量化对比 + 优势/不足分析（预扣 token）。"""
    report = _report_access(report_id, db, user)
    task = report.task

    ensure_can_run(user, AUTO_COMPETITOR_COST)
    if user.role != "admin":
        charge_tokens(db, user, -AUTO_COMPETITOR_COST, "consume",
                      note="AI 竞品发现（TOP5 自动对比）", task_id=task.id)

    keywords = (report.keyword_matrix or {}).get("keywords") or [task.name[:30]]
    engines = task.engines or settings.SIMULATED_ENGINES

    compare = CompetitorCompare(
        report_id=report.id,
        user_id=user.id,
        status="running",
        percent=5,
        source="auto",
        message="已提交到队列",
        my_summary={
            "url": report.url,
            "name": (report.snapshot or {}).get("title") or task.name,
            "is_mine": True,
            "overall_score": report.overall_score,
            "grade": report.grade,
            "eeat_overall": (report.eeat or {}).get("overall"),
            "recognition_rate": (report.core_metrics or {}).get("ai_recognition_rate"),
            "dimensions": {code: d["score"] for code, d in (report.dimensions or {}).items()},
            "vitals": (report.performance or {}).get("vitals", {}),
            "text_length": (report.snapshot or {}).get("text_length", 0),
            "jsonld_count": (report.snapshot or {}).get("jsonld_types") and
                            len(report.snapshot.get("jsonld_types", [])) or 0,
            "page_size_mb": ((report.performance or {}).get("resources") or {}).get("page_size_mb"),
        },
    )
    db.add(compare)
    db.commit()
    db.refresh(compare)

    try:
        auto_compare.delay(compare.id, report.url, keywords, engines)
    except Exception as exc:
        _dispatch_fail(compare, exc, user, AUTO_COMPETITOR_COST, db)

    return CompetitorOut(id=compare.id, report_id=report.id, status=compare.status,
                         percent=compare.percent, message=compare.message,
                         source=compare.source, token_balance=user.token_balance)


@router.get("/reports/{report_id}/competitors/latest", response_model=CompetitorOut)
def latest_compare(report_id: int, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    """该报告最近一次竞品对比（页面刷新后恢复展示）。"""
    report = db.get(MonitorReport, report_id)
    if not report:
        raise HTTPException(404, "报告不存在")
    task = report.task
    if not task:
        raise HTTPException(404, "报告缺少关联任务")
    if user.role != "admin" and task.user_id != user.id:
        raise HTTPException(403, "无权操作该报告")
    compare = db.query(CompetitorCompare).filter(
        CompetitorCompare.report_id == report_id)\
        .order_by(CompetitorCompare.created_at.desc()).first()
    if not compare:
        raise HTTPException(404, "尚未发起竞品对比")
    return CompetitorOut(id=compare.id, report_id=compare.report_id,
                         status=compare.status, percent=compare.percent,
                         message=compare.error or compare.message,
                         result=compare.competitors, source=compare.source)


@router.get("/competitors/{compare_id}", response_model=CompetitorOut)
def get_compare(compare_id: int, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    """查询对比进度/结果（归属校验）。"""
    compare = db.get(CompetitorCompare, compare_id)
    if not compare:
        raise HTTPException(404, "对比任务不存在")
    if user.role != "admin" and compare.user_id != user.id:
        raise HTTPException(403, "无权查看该对比任务")
    return CompetitorOut(id=compare.id, report_id=compare.report_id,
                         status=compare.status, percent=compare.percent,
                         message=compare.error or compare.message,
                         result=compare.competitors, source=compare.source)
