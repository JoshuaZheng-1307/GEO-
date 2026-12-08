"""SEO 附加体检路由：可选模块，扣 5 token，失败自动退款。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import MonitorReport, SeoCheck, User
from app.schemas import SeoOut
from app.services.auth import SEO_COST, charge_tokens, ensure_can_run, get_current_user
from app.tasks.geo_tasks import seo_check

router = APIRouter(prefix="/api", tags=["seo"])


def _report_access(report_id: int, db: Session, user: User) -> MonitorReport:
    report = db.get(MonitorReport, report_id)
    if not report:
        raise HTTPException(404, "报告不存在")
    task = report.task
    if not task:
        raise HTTPException(404, "报告缺少关联任务")
    if user.role != "admin" and task.user_id != user.id:
        raise HTTPException(403, "无权操作该报告")
    return report


def _out(check: SeoCheck, token_balance=None) -> SeoOut:
    return SeoOut(id=check.id, report_id=check.report_id, status=check.status,
                  percent=check.percent, message=check.error or check.message,
                  result=check.result, token_balance=token_balance)


@router.post("/reports/{report_id}/seo", response_model=SeoOut, status_code=201)
def start_seo(report_id: int, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    """发起 SEO 附加体检（预扣 5 token，失败自动退款）。"""
    report = _report_access(report_id, db, user)
    ensure_can_run(user, SEO_COST)
    if user.role != "admin":
        charge_tokens(db, user, -SEO_COST, "consume",
                      note="SEO 附加体检", task_id=report.task_id)

    check = SeoCheck(report_id=report.id, user_id=user.id,
                     status="running", percent=5, message="已提交到队列")
    db.add(check)
    db.commit()
    db.refresh(check)

    try:
        seo_check.delay(check.id)
    except Exception as exc:
        check.status = "failed"
        check.error = f"队列不可用：{exc}"[:500]
        if user.role != "admin":
            charge_tokens(db, user, SEO_COST, "refund",
                          note=f"SEO 体检 #{check.id} 调度失败退款",
                          task_id=report.task_id)
        db.commit()
        raise HTTPException(503, f"分析队列不可用：{exc}")

    return _out(check, user.token_balance)


@router.get("/reports/{report_id}/seo/latest", response_model=SeoOut)
def latest_seo(report_id: int, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    """该报告最近一次 SEO 体检（页面刷新恢复）。"""
    _report_access(report_id, db, user)
    check = db.query(SeoCheck).filter(SeoCheck.report_id == report_id)\
        .order_by(SeoCheck.created_at.desc()).first()
    if not check:
        raise HTTPException(404, "尚未发起 SEO 体检")
    return _out(check)


@router.get("/seo/{check_id}", response_model=SeoOut)
def get_seo(check_id: int, db: Session = Depends(get_db),
            user: User = Depends(get_current_user)):
    """查询 SEO 体检进度/结果（归属校验）。"""
    check = db.get(SeoCheck, check_id)
    if not check:
        raise HTTPException(404, "SEO 体检任务不存在")
    if user.role != "admin" and check.user_id != user.id:
        raise HTTPException(403, "无权查看该体检任务")
    return _out(check)
