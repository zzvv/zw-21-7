from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date
from app.core.database import get_db
from app.models.models import Enrollment, PackagePurchase, Course, CoursePackage
from app.schemas.schemas import EnrollmentOut, EnrollmentCreate
from app.routers.auth import get_current_user, require_role

router = APIRouter()

@router.get("", response_model=List[EnrollmentOut])
def list_enrollments(student_id: Optional[int] = None, status: Optional[str] = None, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    q = db.query(Enrollment)
    if student_id: q = q.filter(Enrollment.student_id == student_id)
    if status: q = q.filter(Enrollment.status == status)
    return q.order_by(Enrollment.created_at.desc()).all()

@router.post("", response_model=EnrollmentOut)
def create_enrollment(data: EnrollmentCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    if data.package_purchase_id:
        pp = db.query(PackagePurchase).filter(PackagePurchase.id == data.package_purchase_id).first()
        if not pp:
            raise HTTPException(status_code=404, detail="套餐购买记录不存在")
        
        if pp.status != "active":
            raise HTTPException(status_code=400, detail="套餐已过期或已完成")
        
        if pp.end_date < date.today():
            pp.status = "expired"
            db.commit()
            raise HTTPException(status_code=400, detail="套餐已过期")
        
        if pp.used_lessons >= pp.total_lessons:
            pp.status = "completed"
            db.commit()
            raise HTTPException(status_code=400, detail="套餐课时已用完")
        
        course = db.query(Course).filter(Course.id == data.course_id).first()
        if not course:
            raise HTTPException(status_code=404, detail="课程不存在")
        
        pkg = db.query(CoursePackage).filter(CoursePackage.id == pp.package_id).first()
        if not pkg:
            raise HTTPException(status_code=404, detail="课程包不存在")
        
        if pkg.instruments and course.instrument:
            instruments = [i.strip() for i in pkg.instruments.split(',')]
            if course.instrument not in instruments:
                raise HTTPException(status_code=400, detail=f"套餐不匹配该课程科目，套餐适用：{pkg.instruments}")
        
        remaining = pp.total_lessons - pp.used_lessons
        if data.total_lessons > remaining:
            raise HTTPException(status_code=400, detail=f"套餐剩余课时不足，剩余{remaining}课时")
    
    e = Enrollment(**data.dict())
    db.add(e)
    db.commit()
    db.refresh(e)
    return e

@router.post("/{eid}/consume")
def consume_lesson(eid: int, db: Session = Depends(get_db), _=require_role("admin", "manager", "teacher")):
    e = db.query(Enrollment).filter(Enrollment.id == eid).first()
    if not e: raise HTTPException(status_code=404, detail="报名不存在")

    package_alert = False
    package_remaining = None

    if e.package_purchase_id:
        pp = db.query(PackagePurchase).filter(PackagePurchase.id == e.package_purchase_id).first()
        if not pp: raise HTTPException(status_code=404, detail="套餐购买记录不存在")
        if pp.status != "active": raise HTTPException(status_code=400, detail="套餐已过期或已完成")
        if pp.end_date < date.today():
            pp.status = "expired"
            db.commit()
            raise HTTPException(status_code=400, detail="套餐已过期")
        if pp.used_lessons >= pp.total_lessons:
            pp.status = "completed"
            db.commit()
            raise HTTPException(status_code=400, detail="套餐课时已用完")

        pp.used_lessons += 1
        if pp.used_lessons >= pp.total_lessons:
            pp.status = "completed"
        package_remaining = pp.total_lessons - pp.used_lessons
        package_alert = package_remaining <= 2

    if e.used_lessons >= e.total_lessons:
        raise HTTPException(status_code=400, detail="课时已用完")

    e.used_lessons += 1
    if e.used_lessons >= e.total_lessons:
        e.status = "completed"

    db.commit()

    result = {"message": "扣课成功", "used_lessons": e.used_lessons}
    if package_remaining is not None:
        result["package_remaining"] = package_remaining
        result["package_alert"] = package_alert
    return result

@router.post("/{eid}/cancel")
def cancel_enrollment(eid: int, db: Session = Depends(get_db), _=require_role("admin", "manager")):
    e = db.query(Enrollment).filter(Enrollment.id == eid).first()
    if not e: raise HTTPException(status_code=404, detail="报名不存在")
    e.status = "cancelled"; db.commit()
    return {"message": "报名已取消"}
