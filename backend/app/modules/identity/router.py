from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from datetime import date
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models import User, PatientProfile

router = APIRouter(prefix="/api/v1/patients", tags=["patients"], dependencies=[Depends(get_current_user)])


class PatientCreate(BaseModel):
    hospital_id: str
    phone: str
    full_name: str
    dob: Optional[date] = None
    gender: Optional[str] = None
    preferred_language: str = "en"


class PatientOut(BaseModel):
    user_id: str
    profile_id: str
    full_name: str
    phone: str

    class Config:
        from_attributes = True


@router.post("", status_code=201, response_model=PatientOut)
async def create_patient(body: PatientCreate, db: AsyncSession = Depends(get_db)):
    # Check if user with this phone already exists
    result = await db.execute(
        select(User).where(User.phone == body.phone, User.hospital_id == body.hospital_id)
    )
    user = result.scalar_one_or_none()

    if not user:
        user = User(hospital_id=body.hospital_id, type="patient", phone=body.phone)
        db.add(user)
        await db.flush()

    profile = PatientProfile(
        primary_user_id=user.id,
        full_name=body.full_name,
        dob=body.dob,
        gender=body.gender,
        preferred_language=body.preferred_language,
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)

    return PatientOut(user_id=user.id, profile_id=profile.id, full_name=profile.full_name, phone=body.phone)


@router.get("/{patient_id}")
async def get_patient(patient_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(PatientProfile).where(PatientProfile.id == patient_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Patient not found")
    return profile
