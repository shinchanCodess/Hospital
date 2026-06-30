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


@router.get("")
async def search_patients(
    hospital_id: str,
    phone: Optional[str] = None,
    name: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Search patients by phone or name (at least one required)."""
    if not phone and not name:
        return []

    if phone:
        user_result = await db.execute(
            select(User).where(User.phone == phone, User.hospital_id == hospital_id, User.type == "patient")
        )
        user = user_result.scalar_one_or_none()
        if not user:
            return []
        user_ids = [user.id]
    else:
        # Name search — find all matching users in this hospital
        user_result = await db.execute(
            select(User).where(User.hospital_id == hospital_id, User.type == "patient")
        )
        user_ids = [u.id for u in user_result.scalars().all()]

    if not user_ids:
        return []

    profiles_result = await db.execute(
        select(PatientProfile, User)
        .join(User, User.id == PatientProfile.primary_user_id)
        .where(PatientProfile.primary_user_id.in_(user_ids))
        .where(PatientProfile.full_name.ilike(f"%{name}%") if name else True)
    )
    rows = profiles_result.all()
    return [
        {
            "profile_id": p.id,
            "full_name": p.full_name,
            "phone": u.phone,
            "gender": p.gender,
            "dob": p.dob.isoformat() if p.dob else None,
            "relation": p.relation_to_user,
        }
        for p, u in rows
    ]


@router.get("/{patient_id}")
async def get_patient(patient_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(PatientProfile).where(PatientProfile.id == patient_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Patient not found")
    return profile
