"""
Telegram booking bot — Finite State Machine.

Entry point: dispatch(update)  — called from the webhook background task.

States
------
ONBOARDING       → new user, collecting their name
MAIN_MENU        → home screen (book / my appointments)
DOCTOR_SELECT    → choose a doctor
DATE_SELECT      → choose a date (next 7 days)
SLOT_SELECT      → choose a time slot
CONFIRM          → review summary before committing
MY_APPOINTMENTS  → list upcoming appointments
APPOINTMENT_ACTION → cancel / back for a selected appointment
CANCEL_CONFIRM   → confirm cancellation
"""
import logging
from datetime import date, datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionLocal
from app.models import (
    Hospital, Doctor, DoctorSchedule, DoctorScheduleOverride,
    HospitalHoliday, User, PatientProfile, ChatSession,
    Appointment, AppointmentEvent, Reminder,
)
from app.modules.conversation.telegram import send_text, send_buttons, send_list

logger = logging.getLogger(__name__)

# ── State constants ───────────────────────────────────────────────────────────
S_ONBOARDING         = "ONBOARDING"
S_MAIN_MENU          = "MAIN_MENU"
S_DOCTOR_SELECT      = "DOCTOR_SELECT"
S_DATE_SELECT        = "DATE_SELECT"
S_SLOT_SELECT        = "SLOT_SELECT"
S_CONFIRM            = "CONFIRM"
S_MY_APPOINTMENTS    = "MY_APPOINTMENTS"
S_APPOINTMENT_ACTION = "APPOINTMENT_ACTION"
S_CANCEL_CONFIRM     = "CANCEL_CONFIRM"


# ── Public entry point ────────────────────────────────────────────────────────

async def dispatch(update: dict) -> None:
    """Create a DB session and route the update through the FSM."""
    async with SessionLocal() as db:
        try:
            await _dispatch(update, db)
        except Exception:
            logger.exception("FSM error | chat_id=%s", update.get("chat_id"))


# ── Core dispatcher ───────────────────────────────────────────────────────────

async def _dispatch(update: dict, db: AsyncSession) -> None:
    chat_id = update["chat_id"]
    text    = (update.get("text") or "").strip()

    user, session, is_new = await _get_or_create(chat_id, db)
    if is_new:
        # Onboarding prompt was already sent inside _get_or_create
        return

    state = session.state

    # /start and /menu reset to main menu from any state (except onboarding)
    if text.lower() in ("/start", "/menu", "menu", "start") and state != S_ONBOARDING:
        await _go_main_menu(chat_id, user, session, db)
        return

    if state == S_ONBOARDING:
        await _handle_onboarding(chat_id, text, user, session, db)
    elif state == S_MAIN_MENU:
        await _handle_main_menu(chat_id, text, user, session, db)
    elif state == S_DOCTOR_SELECT:
        await _handle_doctor_select(chat_id, text, user, session, db)
    elif state == S_DATE_SELECT:
        await _handle_date_select(chat_id, text, user, session, db)
    elif state == S_SLOT_SELECT:
        await _handle_slot_select(chat_id, text, user, session, db)
    elif state == S_CONFIRM:
        await _handle_confirm(chat_id, text, user, session, db)
    elif state == S_MY_APPOINTMENTS:
        await _handle_my_appointments(chat_id, text, user, session, db)
    elif state == S_APPOINTMENT_ACTION:
        await _handle_appointment_action(chat_id, text, user, session, db)
    elif state == S_CANCEL_CONFIRM:
        await _handle_cancel_confirm(chat_id, text, user, session, db)
    else:
        await _go_main_menu(chat_id, user, session, db)


# ── ONBOARDING ────────────────────────────────────────────────────────────────

async def _handle_onboarding(chat_id, text, user, session, db):
    if not text or len(text.strip()) < 2:
        await send_text(chat_id, "Please enter your full name (at least 2 characters).")
        return

    name = text.strip().title()
    profile = await _get_profile(user.id, db)
    if profile:
        profile.full_name = name
    else:
        db.add(PatientProfile(
            primary_user_id=user.id,
            full_name=name,
            relation_to_user="self",
        ))
    await db.commit()
    await _go_main_menu(chat_id, user, session, db)


# ── MAIN_MENU ─────────────────────────────────────────────────────────────────

async def _go_main_menu(chat_id, user, session, db):
    profile = await _get_profile(user.id, db)
    name = profile.full_name.split()[0] if profile else "there"
    await send_buttons(
        chat_id,
        f"👋 Hello, {name}! What would you like to do?",
        [
            {"text": "📅 Book appointment",  "data": "menu_book"},
            {"text": "📋 My appointments",   "data": "menu_myappts"},
        ],
    )
    await _set_state(session, S_MAIN_MENU, {}, db)


async def _handle_main_menu(chat_id, text, user, session, db):
    if text == "menu_book":
        profile = await _get_profile(user.id, db)
        if profile:
            existing = await db.execute(
                select(Appointment, Doctor)
                .join(Doctor, Doctor.id == Appointment.doctor_id)
                .where(
                    Appointment.patient_profile_id == profile.id,
                    Appointment.status.in_(["booked", "checked_in"]),
                    Appointment.slot_start_at >= datetime.utcnow(),
                )
                .order_by(Appointment.slot_start_at)
                .limit(1)
            )
            row = existing.first()
            if row:
                appt, doctor = row
                await send_buttons(
                    chat_id,
                    f"⚠️ You already have an upcoming appointment:\n\n"
                    f"👨‍⚕️ Dr. {doctor.full_name}\n"
                    f"📅 {appt.slot_start_at.strftime('%A, %d %b %Y')}\n"
                    f"🕐 {appt.slot_start_at.strftime('%I:%M %p')}\n\n"
                    f"Please attend or cancel your existing appointment before booking a new one.",
                    [
                        {"text": "📋 View my appointments", "data": "menu_myappts"},
                    ],
                )
                await _set_state(session, S_MAIN_MENU, {}, db)
                return
        await _go_doctor_select(chat_id, user, session, db)
    elif text == "menu_myappts":
        await _go_my_appointments(chat_id, user, session, db)
    else:
        await _go_main_menu(chat_id, user, session, db)


# ── DOCTOR_SELECT ─────────────────────────────────────────────────────────────

async def _go_doctor_select(chat_id, user, session, db):
    hospital_id = await _get_hospital_id(db)
    result = await db.execute(
        select(Doctor).where(Doctor.hospital_id == hospital_id, Doctor.active == True)
    )
    doctors = result.scalars().all()

    if not doctors:
        await send_text(chat_id, "No doctors are available at the moment. Please try again later.")
        await _go_main_menu(chat_id, user, session, db)
        return

    items = [
        {
            "text":        f"Dr. {d.full_name}",
            "data":        f"doctor_{d.id}",
            "description": d.qualifications or "",
        }
        for d in doctors
    ]
    await send_list(chat_id, "👨‍⚕️ Please select a doctor:", items)
    await _set_state(session, S_DOCTOR_SELECT, {}, db)


async def _handle_doctor_select(chat_id, text, user, session, db):
    if text == "back_menu":
        await _go_main_menu(chat_id, user, session, db)
        return
    if not text.startswith("doctor_"):
        await send_text(chat_id, "Please select a doctor from the list above, or type /menu to go back.")
        return

    doctor_id = text[len("doctor_"):]
    result = await db.execute(select(Doctor).where(Doctor.id == doctor_id))
    doctor = result.scalar_one_or_none()
    if not doctor:
        await send_text(chat_id, "Doctor not found. Please try again.")
        return

    ctx = {"doctor_id": doctor_id, "doctor_name": doctor.full_name}
    await _go_date_select(chat_id, user, session, ctx, db)


# ── DATE_SELECT ───────────────────────────────────────────────────────────────

async def _go_date_select(chat_id, user, session, ctx, db):
    today = date.today()
    items = []
    for i in range(1, 8):
        d = today + timedelta(days=i)
        items.append({
            "text": d.strftime("%a, %d %b"),      # e.g. "Thu, 03 Jul"
            "data": f"date_{d.isoformat()}",
        })
    items.append({"text": "🔙 Back", "data": "back_doctor"})

    await send_list(
        chat_id,
        f"📅 <b>Dr. {ctx['doctor_name']}</b>\n\nSelect a date:",
        items,
    )
    await _set_state(session, S_DATE_SELECT, ctx, db)


async def _handle_date_select(chat_id, text, user, session, db):
    ctx = dict(session.context or {})

    if text == "back_doctor":
        await _go_doctor_select(chat_id, user, session, db)
        return
    if not text.startswith("date_"):
        await send_text(chat_id, "Please select a date from the list, or type /menu to go back.")
        return

    try:
        selected_date = date.fromisoformat(text[len("date_"):])
    except ValueError:
        await send_text(chat_id, "Invalid date. Please try again.")
        return

    ctx["date"] = selected_date.isoformat()
    await _go_slot_select(chat_id, user, session, ctx, selected_date, db)


# ── SLOT_SELECT ───────────────────────────────────────────────────────────────

async def _go_slot_select(chat_id, user, session, ctx, selected_date, db):
    slots = await _get_available_slots(ctx["doctor_id"], selected_date, db)

    if not slots:
        await send_buttons(
            chat_id,
            f"😕 No slots available on <b>{selected_date.strftime('%a, %d %b')}</b>.\n\nChoose another date?",
            [
                {"text": "🔙 Choose another date", "data": "back_date"},
                {"text": "🏠 Main menu",            "data": "back_menu"},
            ],
        )
        await _set_state(session, S_SLOT_SELECT, ctx, db)
        return

    items = [
        {
            "text": s["start"].strftime("%I:%M %p"),
            # ISO datetimes truncated to seconds to stay within Telegram's 64-byte limit
            "data": f"slot_{s['start'].strftime('%Y-%m-%dT%H:%M:%S')}|{s['end'].strftime('%Y-%m-%dT%H:%M:%S')}",
        }
        for s in slots[:15]
    ]
    items.append({"text": "🔙 Back", "data": "back_date"})

    await send_list(
        chat_id,
        f"🕐 <b>Dr. {ctx['doctor_name']}</b> — {selected_date.strftime('%a, %d %b')}\n\nSelect a time:",
        items,
    )
    await _set_state(session, S_SLOT_SELECT, ctx, db)


async def _handle_slot_select(chat_id, text, user, session, db):
    ctx = dict(session.context or {})

    if text == "back_date":
        await _go_date_select(chat_id, user, session, ctx, db)
        return
    if text == "back_menu":
        await _go_main_menu(chat_id, user, session, db)
        return
    if not text.startswith("slot_"):
        await send_text(chat_id, "Please select a time slot from the list, or type /menu to go back.")
        return

    try:
        raw = text[len("slot_"):]
        start_str, end_str = raw.split("|")
        slot_start = datetime.fromisoformat(start_str)
        slot_end   = datetime.fromisoformat(end_str)
    except (ValueError, IndexError):
        await send_text(chat_id, "Invalid slot. Please try again.")
        return

    ctx["slot_start"] = slot_start.isoformat()
    ctx["slot_end"]   = slot_end.isoformat()
    await _go_confirm(chat_id, user, session, ctx, db)


# ── CONFIRM ───────────────────────────────────────────────────────────────────

async def _go_confirm(chat_id, user, session, ctx, db):
    slot_start = datetime.fromisoformat(ctx["slot_start"])
    summary = (
        f"📋 <b>Booking Summary</b>\n\n"
        f"👨‍⚕️ Doctor: Dr. {ctx['doctor_name']}\n"
        f"📅 Date: {slot_start.strftime('%A, %d %b %Y')}\n"
        f"🕐 Time: {slot_start.strftime('%I:%M %p')}\n\n"
        f"Confirm your appointment?"
    )
    await send_buttons(
        chat_id,
        summary,
        [
            {"text": "✅ Confirm", "data": "confirm_yes"},
            {"text": "❌ Cancel",  "data": "confirm_no"},
        ],
    )
    await _set_state(session, S_CONFIRM, ctx, db)


async def _handle_confirm(chat_id, text, user, session, db):
    ctx = dict(session.context or {})

    if text == "confirm_no":
        await send_text(chat_id, "Booking cancelled.")
        await _go_main_menu(chat_id, user, session, db)
        return
    if text != "confirm_yes":
        await _go_confirm(chat_id, user, session, ctx, db)
        return

    profile = await _get_profile(user.id, db)
    if not profile:
        await send_text(chat_id, "Profile not found. Please type /start to set up your account.")
        return

    hospital_id = await _get_hospital_id(db)
    slot_start  = datetime.fromisoformat(ctx["slot_start"])
    slot_end    = datetime.fromisoformat(ctx["slot_end"])

    appointment = Appointment(
        hospital_id=hospital_id,
        doctor_id=ctx["doctor_id"],
        patient_profile_id=profile.id,
        slot_start_at=slot_start,
        slot_end_at=slot_end,
        status="booked",
        source="telegram",
    )
    db.add(appointment)

    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        await send_text(
            chat_id,
            "❌ That slot was just taken by someone else. Please choose another time.",
        )
        selected_date = slot_start.date()
        ctx.pop("slot_start", None)
        ctx.pop("slot_end", None)
        await _go_slot_select(chat_id, user, session, ctx, selected_date, db)
        return

    db.add(AppointmentEvent(
        appointment_id=appointment.id,
        event_type="created",
        actor_type="patient",
        payload={"source": "telegram"},
    ))
    db.add(Reminder(
        appointment_id=appointment.id,
        type="24h",
        due_at=slot_start - timedelta(hours=24),
    ))
    db.add(Reminder(
        appointment_id=appointment.id,
        type="2h",
        due_at=slot_start - timedelta(hours=2),
    ))
    await db.commit()

    await send_text(
        chat_id,
        f"✅ <b>Appointment Confirmed!</b>\n\n"
        f"👨‍⚕️ Dr. {ctx['doctor_name']}\n"
        f"📅 {slot_start.strftime('%A, %d %b %Y')}\n"
        f"🕐 {slot_start.strftime('%I:%M %p')}\n\n"
        f"You'll receive a reminder before your appointment.\n"
        f"Type /menu to book another or check your appointments.",
    )
    await _set_state(session, S_MAIN_MENU, {}, db)


# ── MY_APPOINTMENTS ───────────────────────────────────────────────────────────

async def _go_my_appointments(chat_id, user, session, db):
    profile = await _get_profile(user.id, db)
    if not profile:
        await send_text(chat_id, "No profile found. Type /start to set up your account.")
        return

    result = await db.execute(
        select(Appointment, Doctor)
        .join(Doctor, Doctor.id == Appointment.doctor_id)
        .where(
            Appointment.patient_profile_id == profile.id,
            Appointment.status.in_(["booked", "checked_in"]),
            Appointment.slot_start_at >= datetime.utcnow(),
        )
        .order_by(Appointment.slot_start_at)
        .limit(5)
    )
    rows = result.all()

    if not rows:
        await send_buttons(
            chat_id,
            "You have no upcoming appointments.",
            [
                {"text": "📅 Book appointment", "data": "menu_book"},
                {"text": "🔙 Back",             "data": "back_menu"},
            ],
        )
        await _set_state(session, S_MY_APPOINTMENTS, {}, db)
        return

    items = [
        {
            "text": f"Dr. {doc.full_name} — {appt.slot_start_at.strftime('%d %b, %I:%M %p')}",
            "data": f"appt_{appt.id}",
        }
        for appt, doc in rows
    ]
    items.append({"text": "🔙 Back to menu", "data": "back_menu"})
    await send_list(chat_id, "📋 <b>Your upcoming appointments:</b>", items)
    await _set_state(session, S_MY_APPOINTMENTS, {}, db)


async def _handle_my_appointments(chat_id, text, user, session, db):
    if text == "back_menu":
        await _go_main_menu(chat_id, user, session, db)
        return
    if not text.startswith("appt_"):
        await _go_my_appointments(chat_id, user, session, db)
        return

    appt_id = text[len("appt_"):]
    result = await db.execute(
        select(Appointment, Doctor)
        .join(Doctor, Doctor.id == Appointment.doctor_id)
        .where(Appointment.id == appt_id)
    )
    row = result.first()
    if not row:
        await send_text(chat_id, "Appointment not found.")
        await _go_my_appointments(chat_id, user, session, db)
        return

    appt, doctor = row
    detail = (
        f"📋 <b>Appointment Details</b>\n\n"
        f"👨‍⚕️ Dr. {doctor.full_name}\n"
        f"📅 {appt.slot_start_at.strftime('%A, %d %b %Y')}\n"
        f"🕐 {appt.slot_start_at.strftime('%I:%M %p')}\n"
        f"Status: {appt.status.replace('_', ' ').title()}"
    )
    await send_buttons(
        chat_id,
        detail,
        [
            {"text": "❌ Cancel appointment", "data": f"cancel_{appt.id}"},
            {"text": "🔙 Back to list",       "data": "back_list"},
        ],
    )
    ctx = {
        "appt_id":     appt.id,
        "doctor_name": doctor.full_name,
        "slot_start":  appt.slot_start_at.isoformat(),
    }
    await _set_state(session, S_APPOINTMENT_ACTION, ctx, db)


# ── APPOINTMENT_ACTION ────────────────────────────────────────────────────────

async def _handle_appointment_action(chat_id, text, user, session, db):
    ctx = dict(session.context or {})

    if text == "back_list":
        await _go_my_appointments(chat_id, user, session, db)
        return
    if text.startswith("cancel_"):
        slot_start = datetime.fromisoformat(ctx.get("slot_start", datetime.utcnow().isoformat()))
        await send_buttons(
            chat_id,
            f"Are you sure you want to cancel your appointment with "
            f"Dr. {ctx.get('doctor_name', '')} on "
            f"{slot_start.strftime('%d %b at %I:%M %p')}?",
            [
                {"text": "Yes, cancel it", "data": "cancel_yes"},
                {"text": "No, keep it",    "data": "cancel_no"},
            ],
        )
        await _set_state(session, S_CANCEL_CONFIRM, ctx, db)
        return

    await _go_my_appointments(chat_id, user, session, db)


# ── CANCEL_CONFIRM ────────────────────────────────────────────────────────────

async def _handle_cancel_confirm(chat_id, text, user, session, db):
    ctx = dict(session.context or {})

    if text == "cancel_no":
        await send_text(chat_id, "No problem — your appointment is kept.")
        await _go_main_menu(chat_id, user, session, db)
        return

    if text == "cancel_yes":
        appt_id = ctx.get("appt_id")
        result  = await db.execute(select(Appointment).where(Appointment.id == appt_id))
        appt    = result.scalar_one_or_none()

        if appt and appt.status == "booked":
            appt.status        = "cancelled"
            appt.cancel_reason = "patient_request"
            db.add(AppointmentEvent(
                appointment_id=appt.id,
                event_type="cancelled",
                actor_type="patient",
                payload={"reason": "patient_request", "channel": "telegram"},
            ))
            await db.commit()
            await send_text(chat_id, "✅ Your appointment has been cancelled.")
        else:
            await send_text(
                chat_id,
                "This appointment cannot be cancelled — it may have already been completed or cancelled.",
            )

        await _go_main_menu(chat_id, user, session, db)
        return

    await _go_main_menu(chat_id, user, session, db)


# ── Database helpers ──────────────────────────────────────────────────────────

async def _get_or_create(
    chat_id: int, db: AsyncSession
) -> tuple:
    """
    Find or create a User and ChatSession for this Telegram chat_id.
    Uses phone = 'tg_{chat_id}' as the unique identifier.
    Returns (user, session, is_new_user).
    """
    phone       = f"tg_{chat_id}"
    hospital_id = await _get_hospital_id(db)

    # Find or create User
    result = await db.execute(
        select(User).where(User.phone == phone, User.hospital_id == hospital_id)
    )
    user   = result.scalar_one_or_none()
    is_new = False

    if not user:
        user = User(hospital_id=hospital_id, type="patient", phone=phone)
        db.add(user)
        await db.flush()
        is_new = True

    # Find or create ChatSession
    result  = await db.execute(select(ChatSession).where(ChatSession.user_id == user.id))
    session = result.scalar_one_or_none()
    if not session:
        session = ChatSession(user_id=user.id, state=S_ONBOARDING, context={})
        db.add(session)
        await db.flush()

    session.last_seen_at = datetime.utcnow()
    await db.commit()

    if is_new:
        await send_text(
            chat_id,
            "👋 Welcome to <b>MediBook</b>!\n\nI can help you book a doctor appointment.\n\nFirst, what is your full name?",
        )
        await _set_state(session, S_ONBOARDING, {}, db)

    return user, session, is_new


async def _get_hospital_id(db: AsyncSession) -> str:
    result   = await db.execute(select(Hospital).limit(1))
    hospital = result.scalar_one_or_none()
    if not hospital:
        raise RuntimeError("No hospital found in database")
    return hospital.id


async def _get_profile(user_id: str, db: AsyncSession):
    result = await db.execute(
        select(PatientProfile).where(PatientProfile.primary_user_id == user_id)
    )
    return result.scalars().first()


async def _set_state(session: ChatSession, state: str, ctx: dict, db: AsyncSession) -> None:
    session.state   = state
    session.context = ctx
    await db.commit()


async def _get_available_slots(doctor_id: str, target_date: date, db: AsyncSession) -> list[dict]:
    """Return free slots for a doctor on a given date (mirrors scheduling router logic)."""
    weekday = target_date.weekday()

    # Hospital holiday?
    doctor_result = await db.execute(select(Doctor).where(Doctor.id == doctor_id))
    doctor = doctor_result.scalar_one_or_none()
    if doctor:
        holiday = await db.execute(
            select(HospitalHoliday).where(
                HospitalHoliday.hospital_id == doctor.hospital_id,
                HospitalHoliday.date == target_date,
            )
        )
        if holiday.scalar_one_or_none():
            return []

    # Date override (blocked)?
    override_result = await db.execute(
        select(DoctorScheduleOverride).where(
            DoctorScheduleOverride.doctor_id == doctor_id,
            DoctorScheduleOverride.date == target_date,
        )
    )
    override = override_result.scalar_one_or_none()
    if override and override.is_blocked:
        return []

    # Weekly schedule for this weekday
    sched_result = await db.execute(
        select(DoctorSchedule).where(
            DoctorSchedule.doctor_id == doctor_id,
            DoctorSchedule.weekday == weekday,
            DoctorSchedule.effective_from <= target_date,
        ).order_by(DoctorSchedule.effective_from.desc())
    )
    schedule = sched_result.scalars().first()
    if not schedule:
        return []

    start_time   = override.start_time if (override and override.start_time) else schedule.start_time
    end_time     = override.end_time   if (override and override.end_time)   else schedule.end_time
    slot_minutes = schedule.slot_minutes

    # Already-booked slots
    booked_result = await db.execute(
        select(Appointment.slot_start_at).where(
            Appointment.doctor_id == doctor_id,
            Appointment.status.in_(["booked", "checked_in"]),
            Appointment.slot_start_at >= datetime.combine(target_date, start_time),
            Appointment.slot_start_at <  datetime.combine(target_date, end_time),
        )
    )
    booked = {r[0] for r in booked_result.all()}

    # Generate all slots, subtract booked
    slots   = []
    current = datetime.combine(target_date, start_time)
    end_dt  = datetime.combine(target_date, end_time)
    delta   = timedelta(minutes=slot_minutes)
    while current + delta <= end_dt:
        if current not in booked:
            slots.append({"start": current, "end": current + delta})
        current += delta

    return slots
