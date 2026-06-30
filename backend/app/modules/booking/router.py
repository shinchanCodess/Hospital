from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models import Appointment, AppointmentEvent, Doctor, Reminder
from app.modules.booking.schemas import (
    AppointmentCreate, AppointmentOut, AppointmentEventOut,
    RescheduleRequest, CancelRequest,
)

router = APIRouter(prefix="/api/v1/appointments", tags=["appointments"], dependencies=[Depends(get_current_user)])

# Valid status transitions
TRANSITIONS = {
    "booked":     {"cancel", "check-in", "no_show"},
    "checked_in": {"complete", "cancel"},
}


@router.get("", response_model=list[AppointmentOut])
async def list_appointments(
    doctor_id: str | None = None,
    patient_profile_id: str | None = None,
    status: str | None = None,
    from_: str | None = None,
    to: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    query = select(Appointment)
    if doctor_id:
        query = query.where(Appointment.doctor_id == doctor_id)
    if patient_profile_id:
        query = query.where(Appointment.patient_profile_id == patient_profile_id)
    if status:
        query = query.where(Appointment.status == status)
    if from_:
        query = query.where(Appointment.slot_start_at >= datetime.fromisoformat(from_))
    if to:
        query = query.where(Appointment.slot_start_at <= datetime.fromisoformat(to))
    query = query.order_by(Appointment.slot_start_at)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("", response_model=AppointmentOut, status_code=201)
async def create_appointment(body: AppointmentCreate, db: AsyncSession = Depends(get_db)):
    doctor = await _get_doctor(body.doctor_id, db)
    slot_end = body.slot_start_at + timedelta(minutes=doctor.default_slot_minutes)

    appointment = Appointment(
        hospital_id=body.hospital_id,
        doctor_id=body.doctor_id,
        patient_profile_id=body.patient_profile_id,
        slot_start_at=body.slot_start_at,
        slot_end_at=slot_end,
        status="booked",
        source=body.source,
    )
    db.add(appointment)

    try:
        await db.flush()  # triggers unique index check before commit
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Slot already booked. Please choose another time.")

    # Audit event
    db.add(AppointmentEvent(
        appointment_id=appointment.id,
        event_type="created",
        actor_type="staff" if body.source in ("admin", "walk_in") else "patient",
        payload={"slot_start_at": body.slot_start_at.isoformat(), "source": body.source},
    ))

    # Schedule reminders
    db.add(Reminder(appointment_id=appointment.id, type="24h", due_at=body.slot_start_at - timedelta(hours=24)))
    db.add(Reminder(appointment_id=appointment.id, type="2h",  due_at=body.slot_start_at - timedelta(hours=2)))

    await db.commit()
    await db.refresh(appointment)
    return appointment


@router.post("/{appointment_id}/cancel", response_model=AppointmentOut)
async def cancel_appointment(
    appointment_id: str,
    body: CancelRequest,
    db: AsyncSession = Depends(get_db),
):
    appointment = await _get_appointment(appointment_id, db)
    _assert_transition(appointment.status, "cancel")

    appointment.status = "cancelled"
    appointment.cancel_reason = body.reason
    db.add(AppointmentEvent(
        appointment_id=appointment.id,
        event_type="cancelled",
        actor_type="staff",
        payload={"reason": body.reason},
    ))
    await db.commit()
    await db.refresh(appointment)
    return appointment


@router.post("/{appointment_id}/check-in", response_model=AppointmentOut)
async def check_in(appointment_id: str, db: AsyncSession = Depends(get_db)):
    appointment = await _get_appointment(appointment_id, db)
    _assert_transition(appointment.status, "check-in")

    appointment.status = "checked_in"
    db.add(AppointmentEvent(
        appointment_id=appointment.id,
        event_type="checked_in",
        actor_type="staff",
    ))
    await db.commit()
    await db.refresh(appointment)
    return appointment


@router.post("/{appointment_id}/complete", response_model=AppointmentOut)
async def complete(appointment_id: str, db: AsyncSession = Depends(get_db)):
    appointment = await _get_appointment(appointment_id, db)
    _assert_transition(appointment.status, "complete")

    appointment.status = "completed"
    db.add(AppointmentEvent(
        appointment_id=appointment.id,
        event_type="completed",
        actor_type="staff",
    ))
    await db.commit()
    await db.refresh(appointment)
    return appointment


@router.post("/{appointment_id}/reschedule", response_model=AppointmentOut)
async def reschedule(
    appointment_id: str,
    body: RescheduleRequest,
    db: AsyncSession = Depends(get_db),
):
    old = await _get_appointment(appointment_id, db)
    _assert_transition(old.status, "cancel")

    doctor = await _get_doctor(old.doctor_id, db)
    slot_end = body.new_slot_start_at + timedelta(minutes=doctor.default_slot_minutes)

    # Cancel the old appointment
    old.status = "cancelled"
    old.cancel_reason = "rescheduled"
    db.add(AppointmentEvent(
        appointment_id=old.id,
        event_type="cancelled",
        actor_type="staff",
        payload={"reason": "rescheduled"},
    ))

    # Create the new appointment
    new_appt = Appointment(
        hospital_id=old.hospital_id,
        doctor_id=old.doctor_id,
        patient_profile_id=old.patient_profile_id,
        slot_start_at=body.new_slot_start_at,
        slot_end_at=slot_end,
        status="booked",
        source=old.source,
    )
    db.add(new_appt)

    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="New slot already booked. Please choose another time.")

    db.add(AppointmentEvent(
        appointment_id=new_appt.id,
        event_type="created",
        actor_type="staff",
        payload={"slot_start_at": body.new_slot_start_at.isoformat(), "rescheduled_from": old.id},
    ))
    db.add(Reminder(appointment_id=new_appt.id, type="24h", due_at=body.new_slot_start_at - timedelta(hours=24)))
    db.add(Reminder(appointment_id=new_appt.id, type="2h",  due_at=body.new_slot_start_at - timedelta(hours=2)))

    await db.commit()
    await db.refresh(new_appt)
    return new_appt


@router.get("/{appointment_id}/history", response_model=list[AppointmentEventOut])
async def get_history(appointment_id: str, db: AsyncSession = Depends(get_db)):
    await _get_appointment(appointment_id, db)  # 404 if not found
    result = await db.execute(
        select(AppointmentEvent)
        .where(AppointmentEvent.appointment_id == appointment_id)
        .order_by(AppointmentEvent.occurred_at)
    )
    return result.scalars().all()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _get_appointment(appointment_id: str, db: AsyncSession) -> Appointment:
    result = await db.execute(select(Appointment).where(Appointment.id == appointment_id))
    appt = result.scalar_one_or_none()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    return appt


async def _get_doctor(doctor_id: str, db: AsyncSession) -> Doctor:
    result = await db.execute(select(Doctor).where(Doctor.id == doctor_id))
    doctor = result.scalar_one_or_none()
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return doctor


def _assert_transition(current_status: str, action: str):
    allowed = TRANSITIONS.get(current_status, set())
    if action not in allowed:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot perform '{action}' on appointment with status '{current_status}'",
        )
