from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class AppointmentCreate(BaseModel):
    hospital_id: str
    doctor_id: str
    patient_profile_id: str
    slot_start_at: datetime
    source: str = "admin"  # whatsapp | admin | walk_in


class RescheduleRequest(BaseModel):
    new_slot_start_at: datetime


class CancelRequest(BaseModel):
    reason: Optional[str] = None


class AppointmentOut(BaseModel):
    id: str
    hospital_id: str
    doctor_id: str
    patient_profile_id: str
    slot_start_at: datetime
    slot_end_at: datetime
    status: str
    source: str

    class Config:
        from_attributes = True


class AppointmentEventOut(BaseModel):
    event_type: str
    actor_type: Optional[str]
    payload: Optional[dict]
    occurred_at: datetime

    class Config:
        from_attributes = True
