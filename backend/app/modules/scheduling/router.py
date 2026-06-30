from datetime import date, datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models import Doctor, DoctorSchedule, DoctorScheduleOverride, Appointment, HospitalHoliday
from app.modules.scheduling.schemas import ScheduleSet, OverrideCreate, SlotOut

router = APIRouter(prefix="/api/v1/doctors", tags=["scheduling"], dependencies=[Depends(get_current_user)])


@router.put("/{doctor_id}/schedule", status_code=204)
async def set_schedule(
    doctor_id: str,
    body: ScheduleSet,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Doctor).where(Doctor.id == doctor_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Doctor not found")

    effective_from = date.fromisoformat(body.effective_from)

    # Replace existing schedule entries from this effective_from date
    await db.execute(
        delete(DoctorSchedule).where(
            DoctorSchedule.doctor_id == doctor_id,
            DoctorSchedule.effective_from == effective_from,
        )
    )
    for entry in body.entries:
        db.add(DoctorSchedule(
            doctor_id=doctor_id,
            weekday=entry.weekday,
            start_time=entry.start_time,
            end_time=entry.end_time,
            slot_minutes=entry.slot_minutes,
            effective_from=effective_from,
        ))
    await db.commit()


@router.post("/{doctor_id}/schedule/overrides", status_code=201)
async def add_override(
    doctor_id: str,
    body: OverrideCreate,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Doctor).where(Doctor.id == doctor_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Doctor not found")

    override = DoctorScheduleOverride(
        doctor_id=doctor_id,
        date=date.fromisoformat(body.date),
        is_blocked=body.is_blocked,
        start_time=body.start_time,
        end_time=body.end_time,
        reason=body.reason,
    )
    db.add(override)
    await db.commit()
    return {"detail": "Override added"}


@router.get("/{doctor_id}/slots", response_model=list[SlotOut])
async def get_slots(
    doctor_id: str,
    date: str,
    db: AsyncSession = Depends(get_db),
):
    target_date = _parse_date(date)
    doctor = await _get_doctor(doctor_id, db)

    # 1. Check hospital holiday
    holiday = await db.execute(
        select(HospitalHoliday).where(
            HospitalHoliday.hospital_id == doctor.hospital_id,
            HospitalHoliday.date == target_date,
        )
    )
    if holiday.scalar_one_or_none():
        return []

    # 2. Check for a date override
    override_result = await db.execute(
        select(DoctorScheduleOverride).where(
            DoctorScheduleOverride.doctor_id == doctor_id,
            DoctorScheduleOverride.date == target_date,
        )
    )
    override = override_result.scalar_one_or_none()
    if override and override.is_blocked:
        return []

    # 3. Get the weekly schedule for this weekday
    weekday = target_date.weekday()  # 0=Mon, 6=Sun
    schedule_result = await db.execute(
        select(DoctorSchedule).where(
            DoctorSchedule.doctor_id == doctor_id,
            DoctorSchedule.weekday == weekday,
            DoctorSchedule.effective_from <= target_date,
        ).order_by(DoctorSchedule.effective_from.desc())
    )
    schedule = schedule_result.scalars().first()
    if not schedule:
        return []

    # 4. Determine working window (override can change times without blocking)
    start_time = override.start_time if (override and override.start_time) else schedule.start_time
    end_time = override.end_time if (override and override.end_time) else schedule.end_time
    slot_minutes = schedule.slot_minutes

    # 5. Generate all possible slots for the day
    all_slots = _generate_slots(target_date, start_time, end_time, slot_minutes)

    # 6. Subtract already-booked slots
    booked_result = await db.execute(
        select(Appointment.slot_start_at).where(
            Appointment.doctor_id == doctor_id,
            Appointment.status.in_(["booked", "checked_in"]),
            Appointment.slot_start_at >= datetime.combine(target_date, start_time),
            Appointment.slot_start_at < datetime.combine(target_date, end_time),
        )
    )
    booked_starts = {row[0] for row in booked_result.all()}

    return [s for s in all_slots if s["slot_start_at"] not in booked_starts]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _generate_slots(
    target_date: date,
    start_time,
    end_time,
    slot_minutes: int,
) -> list[dict]:
    slots = []
    current = datetime.combine(target_date, start_time)
    end = datetime.combine(target_date, end_time)
    delta = timedelta(minutes=slot_minutes)
    while current + delta <= end:
        slots.append({"slot_start_at": current, "slot_end_at": current + delta})
        current += delta
    return slots


def _parse_date(date_str: str) -> date:
    try:
        return date.fromisoformat(date_str)
    except ValueError:
        raise HTTPException(status_code=422, detail="date must be YYYY-MM-DD")


async def _get_doctor(doctor_id: str, db: AsyncSession) -> Doctor:
    result = await db.execute(select(Doctor).where(Doctor.id == doctor_id))
    doctor = result.scalar_one_or_none()
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return doctor
