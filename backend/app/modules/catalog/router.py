from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models import Doctor, User
from app.modules.catalog.schemas import DoctorCreate, DoctorUpdate, DoctorOut

router = APIRouter(prefix="/api/v1/doctors", tags=["doctors"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=list[DoctorOut])
async def list_doctors(
    department_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    query = select(Doctor).where(Doctor.active == True)
    if department_id:
        query = query.where(Doctor.department_id == department_id)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("", response_model=DoctorOut, status_code=201)
async def create_doctor(body: DoctorCreate, db: AsyncSession = Depends(get_db)):
    doctor = Doctor(**body.model_dump())
    db.add(doctor)
    await db.commit()
    await db.refresh(doctor)
    return doctor


@router.patch("/{doctor_id}", response_model=DoctorOut)
async def update_doctor(
    doctor_id: str,
    body: DoctorUpdate,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Doctor).where(Doctor.id == doctor_id))
    doctor = result.scalar_one_or_none()
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(doctor, field, value)
    await db.commit()
    await db.refresh(doctor)
    return doctor
