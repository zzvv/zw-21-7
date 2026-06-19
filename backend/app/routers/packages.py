from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date, timedelta
from app.core.database import get_db
from app.models.models import CoursePackage, PackagePurchase, Enrollment, Course
from app.schemas.schemas import CoursePackageOut, CoursePackageCreate, PackagePurchaseOut, PackagePurchaseCreate
from app.routers.auth import get_current_user, require_role

router = APIRouter()

@router.get("", response_model=List[CoursePackageOut])
def list_packages(instrument: Optional[str] = None, is_active: Optional[bool] = None, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    q = db.query(CoursePackage)
    if instrument: q = q.filter(CoursePackage.instruments.like(f'%{instrument}%'))
    if is_active is not None: q = q.filter(CoursePackage.is_active == is_active)
    return q.order_by(CoursePackage.created_at.desc()).all()

@router.get("/{pid}", response_model=CoursePackageOut)
def get_package(pid: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    p = db.query(CoursePackage).filter(CoursePackage.id == pid).first()
    if not p: raise HTTPException(status_code=404, detail="课程包不存在")
    return p

@router.post("", response_model=CoursePackageOut)
def create_package(data: CoursePackageCreate, db: Session = Depends(get_db), _=require_role("admin", "manager")):
    p = CoursePackage(**data.dict(), total_lessons=data.base_lessons + data.bonus_lessons)
    db.add(p); db.commit(); db.refresh(p); return p

@router.put("/{pid}", response_model=CoursePackageOut)
def update_package(pid: int, data: CoursePackageCreate, db: Session = Depends(get_db), _=require_role("admin", "manager")):
    p = db.query(CoursePackage).filter(CoursePackage.id == pid).first()
    if not p: raise HTTPException(status_code=404, detail="课程包不存在")
    for k, v in data.dict().items(): setattr(p, k, v)
    p.total_lessons = p.base_lessons + p.bonus_lessons
    db.commit(); db.refresh(p); return p

@router.delete("/{pid}")
def delete_package(pid: int, db: Session = Depends(get_db), _=require_role("admin", "manager")):
    p = db.query(CoursePackage).filter(CoursePackage.id == pid).first()
    if not p: raise HTTPException(status_code=404, detail="课程包不存在")
    p.is_active = False; db.commit()
    return {"message": "课程包已禁用"}

@router.get("/purchases", response_model=List[PackagePurchaseOut])
def list_purchases(student_id: Optional[int] = None, status: Optional[str] = None, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    q = db.query(PackagePurchase)
    if student_id: q = q.filter(PackagePurchase.student_id == student_id)
    if status: q = q.filter(PackagePurchase.status == status)
    return q.order_by(PackagePurchase.created_at.desc()).all()

@router.post("/purchases", response_model=PackagePurchaseOut)
def purchase_package(data: PackagePurchaseCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    pkg = db.query(CoursePackage).filter(CoursePackage.id == data.package_id).first()
    if not pkg: raise HTTPException(status_code=404, detail="课程包不存在")
    if not pkg.is_active: raise HTTPException(status_code=400, detail="课程包已禁用")
    today = date.today()
    pp = PackagePurchase(
        student_id=data.student_id,
        package_id=data.package_id,
        total_lessons=pkg.total_lessons,
        used_lessons=0,
        amount=data.amount,
        start_date=today,
        end_date=today + timedelta(days=pkg.valid_days)
    )
    db.add(pp); db.commit(); db.refresh(pp); return pp

@router.post("/purchases/{pid}/consume")
def consume_package(pid: int, db: Session = Depends(get_db), _=require_role("admin", "manager", "teacher")):
    pp = db.query(PackagePurchase).filter(PackagePurchase.id == pid).first()
    if not pp: raise HTTPException(status_code=404, detail="购买记录不存在")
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
    db.commit()
    remaining = pp.total_lessons - pp.used_lessons
    alert = remaining <= 2
    return {"message": "扣课成功", "used_lessons": pp.used_lessons, "remaining": remaining, "alert": alert}

@router.get("/purchases/{pid}/available")
def get_available_purchases(pid: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    pp = db.query(PackagePurchase).filter(PackagePurchase.id == pid).first()
    if not pp: raise HTTPException(status_code=404, detail="购买记录不存在")
    remaining = pp.total_lessons - pp.used_lessons
    is_valid = pp.status == "active" and pp.end_date >= date.today()
    return {"purchase_id": pp.id, "remaining": remaining, "is_valid": is_valid, "end_date": pp.end_date}

@router.get("/students/{sid}/packages", response_model=List[PackagePurchaseOut])
def get_student_packages(sid: int, instrument: Optional[str] = None, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    q = db.query(PackagePurchase).filter(PackagePurchase.student_id == sid)
    q = q.filter(PackagePurchase.status == "active")
    q = q.filter(PackagePurchase.end_date >= date.today())
    q = q.filter(PackagePurchase.used_lessons < PackagePurchase.total_lessons)
    
    if instrument:
        q = q.join(CoursePackage).filter(CoursePackage.instruments.like(f'%{instrument}%'))
    
    return q.order_by(PackagePurchase.created_at.desc()).all()
