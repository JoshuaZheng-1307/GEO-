"""优化补丁包路由：从报告生成可部署产物（只读生成，不消耗 token）。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import MonitorReport, User
from app.services.auth import get_current_user
from app.services.optimizer import build_patchkit

router = APIRouter(prefix="/api", tags=["patchkit"])


@router.get("/reports/{report_id}/patchkit")
def get_patchkit(report_id: int, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    """生成/返回该报告的优化补丁包（归属校验；免费，不扣 token）。"""
    report = db.get(MonitorReport, report_id)
    if not report:
        raise HTTPException(404, "报告不存在")
    task = report.task
    if not task:
        raise HTTPException(404, "报告缺少关联任务")
    if user.role != "admin" and task.user_id != user.id:
        raise HTTPException(403, "无权访问该报告")
    return build_patchkit(report, task, user)
