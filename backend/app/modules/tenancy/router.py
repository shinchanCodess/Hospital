from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models import Hospital, Department

router = APIRouter(prefix="/api/v1", tags=["tenancy"], dependencies=[Depends(get_current_user)])


class HospitalCreate(BaseModel):
    name: str
    timezone: str = "Asia/Kolkata"


class DepartmentCreate(BaseModel):
    hospital_id: str
    name: str


@router.post("/hospitals", status_code=201)
async def create_hospital(body: HospitalCreate, db: AsyncSession = Depends(get_db)):
    hospital = Hospital(name=body.name, timezone=body.timezone)
    db.add(hospital)
    await db.commit()
    await db.refresh(hospital)
    return {"id": hospital.id, "name": hospital.name}


@router.get("/hospitals")
async def list_hospitals(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Hospital))
    return [{"id": h.id, "name": h.name} for h in result.scalars().all()]


@router.post("/departments", status_code=201)
async def create_department(body: DepartmentCreate, db: AsyncSession = Depends(get_db)):
    dept = Department(hospital_id=body.hospital_id, name=body.name)
    db.add(dept)
    await db.commit()
    await db.refresh(dept)
    return {"id": dept.id, "name": dept.name}


@router.get("/departments")
async def list_departments(hospital_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Department).where(Department.hospital_id == hospital_id, Department.active == True)
    )
    return [{"id": d.id, "name": d.name} for d in result.scalars().all()]
