from pydantic import BaseModel
from typing import Optional


class DoctorCreate(BaseModel):
    hospital_id: str
    department_id: str
    full_name: str
    qualifications: Optional[str] = None
    consultation_fee: Optional[float] = None
    default_slot_minutes: int = 15


class DoctorUpdate(BaseModel):
    full_name: Optional[str] = None
    qualifications: Optional[str] = None
    consultation_fee: Optional[float] = None
    default_slot_minutes: Optional[int] = None
    active: Optional[bool] = None


class DoctorOut(BaseModel):
    id: str
    hospital_id: str
    department_id: str
    full_name: str
    qualifications: Optional[str]
    consultation_fee: Optional[float]
    default_slot_minutes: int
    active: bool

    class Config:
        from_attributes = True
