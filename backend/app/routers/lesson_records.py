from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date
from app.core.database import get_db
from app.models.models import LessonRecord, Enrollment, PackagePurchase
from app.schemas.schemas import LessonRecordOut, LessonRecordCreate, LessonDeductionResult
from app.routers.auth import get_current_user, require_role

router = APIRouter()

def get_balance_info(db: Session, enrollment_id: int):
    e = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
    if not e:
        return {}
    
    result = {
        "enrollment_remaining": e.total_lessons - e.used_lessons,
        "enrollment_alert": (e.total_lessons - e.used_lessons) <= 2
    }
    
    if e.package_purchase_id:
        pp = db.query(PackagePurchase).filter(PackagePurchase.id == e.package_purchase_id).first()
        if pp:
            result["package_remaining"] = pp.total_lessons - pp.used_lessons
            result["package_alert"] = (pp.total_lessons - pp.used_lessons) <= 2
    
    return result

def deduct_lesson(db: Session, enrollment_id: int):
    e = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
    if not e:
        return {"success": False, "message": "报名不存在"}
    
    package_alert = False
    package_remaining = None

    if e.package_purchase_id:
        pp = db.query(PackagePurchase).filter(PackagePurchase.id == e.package_purchase_id).first()
        if not pp:
            return {"success": False, "message": "套餐购买记录不存在"}
        if pp.status != "active":
            return {"success": False, "message": "套餐已过期或已完成"}
        if pp.end_date < date.today():
            pp.status = "expired"
            db.commit()
            return {"success": False, "message": "套餐已过期"}
        if pp.used_lessons >= pp.total_lessons:
            pp.status = "completed"
            db.commit()
            return {"success": False, "message": "套餐课时已用完"}
        
        pp.used_lessons += 1
        if pp.used_lessons >= pp.total_lessons:
            pp.status = "completed"
        package_remaining = pp.total_lessons - pp.used_lessons
        package_alert = package_remaining <= 2

    if e.used_lessons >= e.total_lessons:
        return {"success": False, "message": "报名课时已用完"}
    
    e.used_lessons += 1
    if e.used_lessons >= e.total_lessons:
        e.status = "completed"
    
    db.commit()
    
    result = {"success": True, "message": "扣课成功"}
    if package_remaining is not None:
        result["package_remaining"] = package_remaining
        result["package_alert"] = package_alert
    result["enrollment_remaining"] = e.total_lessons - e.used_lessons
    result["enrollment_alert"] = result["enrollment_remaining"] <= 2
    return result

def refund_lesson(db: Session, enrollment_id: int):
    e = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
    if not e:
        return {"success": False, "message": "报名不存在"}
    
    if e.used_lessons <= 0:
        return {"success": True, "message": "无需退还"}
    
    e.used_lessons -= 1
    if e.status == "completed" and e.used_lessons < e.total_lessons:
        e.status = "active"

    if e.package_purchase_id:
        pp = db.query(PackagePurchase).filter(PackagePurchase.id == e.package_purchase_id).first()
        if pp and pp.used_lessons > 0:
            pp.used_lessons -= 1
            if pp.status == "completed" and pp.used_lessons < pp.total_lessons:
                pp.status = "active"
    
    db.commit()
    return {"success": True, "message": "已退还课时"}

@router.get("", response_model=List[LessonRecordOut])
def list_records(enrollment_id: Optional[int] = None, start: Optional[date] = None, end: Optional[date] = None, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    q = db.query(LessonRecord).order_by(LessonRecord.lesson_date.desc())
    if enrollment_id: q = q.filter(LessonRecord.enrollment_id == enrollment_id)
    if start: q = q.filter(LessonRecord.lesson_date >= start)
    if end: q = q.filter(LessonRecord.lesson_date <= end)
    return q.all()

@router.post("", response_model=LessonDeductionResult)
def create_record(data: LessonRecordCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    r = LessonRecord(**data.dict())
    
    operation = "create"
    balance_info = {}
    
    if data.status == "attended":
        deduct_result = deduct_lesson(db, data.enrollment_id)
        if deduct_result["success"]:
            r.lesson_deducted = True
            operation = "deduct"
            balance_info = {
                "package_remaining": deduct_result.get("package_remaining"),
                "package_alert": deduct_result.get("package_alert", False),
                "enrollment_remaining": deduct_result.get("enrollment_remaining"),
                "enrollment_alert": deduct_result.get("enrollment_alert", False)
            }
        else:
            db.rollback()
            raise HTTPException(status_code=400, detail=deduct_result["message"])
    else:
        balance_info = get_balance_info(db, data.enrollment_id)
    
    db.add(r)
    db.commit()
    db.refresh(r)
    
    return LessonDeductionResult(record=r, operation=operation, **balance_info)

@router.put("/{rid}", response_model=LessonDeductionResult)
def update_record(rid: int, data: LessonRecordCreate, db: Session = Depends(get_db), _=require_role("admin", "manager", "teacher")):
    r = db.query(LessonRecord).filter(LessonRecord.id == rid).first()
    if not r:
        raise HTTPException(status_code=404, detail="记录不存在")
    
    old_status = r.status
    old_deducted = r.lesson_deducted
    
    operation = "update"
    balance_info = {}
    
    for k, v in data.dict().items():
        setattr(r, k, v)
    
    if old_status != data.status:
        if data.status == "attended" and not old_deducted:
            deduct_result = deduct_lesson(db, data.enrollment_id)
            if deduct_result["success"]:
                r.lesson_deducted = True
                operation = "deduct"
                balance_info = {
                    "package_remaining": deduct_result.get("package_remaining"),
                    "package_alert": deduct_result.get("package_alert", False),
                    "enrollment_remaining": deduct_result.get("enrollment_remaining"),
                    "enrollment_alert": deduct_result.get("enrollment_alert", False)
                }
            else:
                db.rollback()
                raise HTTPException(status_code=400, detail=deduct_result["message"])
        elif data.status == "absent" and old_deducted:
            refund_result = refund_lesson(db, data.enrollment_id)
            if refund_result["success"]:
                r.lesson_deducted = False
                operation = "refund"
                balance_info = get_balance_info(db, data.enrollment_id)
            else:
                db.rollback()
                raise HTTPException(status_code=400, detail=refund_result["message"])
    else:
        balance_info = get_balance_info(db, data.enrollment_id)
    
    db.commit()
    db.refresh(r)
    
    return LessonDeductionResult(record=r, operation=operation, **balance_info)

@router.delete("/{rid}")
def delete_record(rid: int, db: Session = Depends(get_db), _=require_role("admin", "manager")):
    r = db.query(LessonRecord).filter(LessonRecord.id == rid).first()
    if not r:
        raise HTTPException(status_code=404, detail="记录不存在")
    
    operation = "delete"
    balance_info = {}
    
    if r.lesson_deducted and r.status == "attended":
        refund_result = refund_lesson(db, r.enrollment_id)
        if refund_result["success"]:
            operation = "refund"
            balance_info = get_balance_info(db, r.enrollment_id)
        else:
            db.rollback()
            raise HTTPException(status_code=400, detail=refund_result["message"])
    
    db.delete(r)
    db.commit()
    
    return {"message": "记录已删除", "operation": operation, **balance_info}
