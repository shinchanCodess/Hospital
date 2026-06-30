import uuid
from datetime import datetime, date, time
from sqlalchemy import (
    String, Text, Boolean, Integer, Numeric, SmallInteger,
    Date, Time, DateTime, ForeignKey, JSON, UniqueConstraint, Index,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


def new_uuid() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Tenancy
# ---------------------------------------------------------------------------

class Hospital(Base):
    __tablename__ = "hospitals"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    timezone: Mapped[str] = mapped_column(String(100), nullable=False, default="Asia/Kolkata")
    working_hours: Mapped[dict] = mapped_column(JSON, nullable=True)
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    departments: Mapped[list["Department"]] = relationship(back_populates="hospital")


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    hospital_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("hospitals.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    hospital: Mapped["Hospital"] = relationship(back_populates="departments")
    doctors: Mapped[list["Doctor"]] = relationship(back_populates="department")

    __table_args__ = (Index("ix_departments_hospital_id", "hospital_id"),)


# ---------------------------------------------------------------------------
# Catalog
# ---------------------------------------------------------------------------

class Doctor(Base):
    __tablename__ = "doctors"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    hospital_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("hospitals.id"), nullable=False)
    department_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("departments.id"), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    qualifications: Mapped[str] = mapped_column(Text, nullable=True)
    consultation_fee: Mapped[float] = mapped_column(Numeric(10, 2), nullable=True)
    default_slot_minutes: Mapped[int] = mapped_column(Integer, default=15)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    department: Mapped["Department"] = relationship(back_populates="doctors")
    schedules: Mapped[list["DoctorSchedule"]] = relationship(back_populates="doctor")
    overrides: Mapped[list["DoctorScheduleOverride"]] = relationship(back_populates="doctor")

    __table_args__ = (Index("ix_doctors_hospital_dept", "hospital_id", "department_id"),)


# ---------------------------------------------------------------------------
# Scheduling
# ---------------------------------------------------------------------------

class DoctorSchedule(Base):
    __tablename__ = "doctor_schedules"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    doctor_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("doctors.id"), nullable=False)
    weekday: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # 0=Mon .. 6=Sun
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date] = mapped_column(Date, nullable=True)
    slot_minutes: Mapped[int] = mapped_column(Integer, default=15)

    doctor: Mapped["Doctor"] = relationship(back_populates="schedules")


class DoctorScheduleOverride(Base):
    __tablename__ = "doctor_schedule_overrides"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    doctor_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("doctors.id"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=True)
    end_time: Mapped[time] = mapped_column(Time, nullable=True)
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    reason: Mapped[str] = mapped_column(Text, nullable=True)

    doctor: Mapped["Doctor"] = relationship(back_populates="overrides")

    __table_args__ = (Index("ix_overrides_doctor_date", "doctor_id", "date"),)


# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    hospital_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("hospitals.id"), nullable=True)
    type: Mapped[str] = mapped_column(String(20), nullable=False)  # patient | staff
    phone: Mapped[str] = mapped_column(String(20), nullable=True)
    email: Mapped[str] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    patient_profiles: Mapped[list["PatientProfile"]] = relationship(back_populates="primary_user")
    staff_user: Mapped["StaffUser"] = relationship(back_populates="user", uselist=False)
    chat_sessions: Mapped[list["ChatSession"]] = relationship(back_populates="user")


class PatientProfile(Base):
    __tablename__ = "patient_profiles"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    primary_user_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    dob: Mapped[date] = mapped_column(Date, nullable=True)
    gender: Mapped[str] = mapped_column(String(20), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(10), default="en")
    relation_to_user: Mapped[str] = mapped_column(String(50), default="self")

    primary_user: Mapped["User"] = relationship(back_populates="patient_profiles")
    appointments: Mapped[list["Appointment"]] = relationship(back_populates="patient_profile")


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    permissions: Mapped[dict] = mapped_column(JSON, nullable=True)

    staff_users: Mapped[list["StaffUser"]] = relationship(back_populates="role")


class StaffUser(Base):
    __tablename__ = "staff_users"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("users.id"), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("roles.id"), nullable=True)

    user: Mapped["User"] = relationship(back_populates="staff_user")
    role: Mapped["Role"] = relationship(back_populates="staff_users")


# ---------------------------------------------------------------------------
# Booking
# ---------------------------------------------------------------------------

class Appointment(Base):
    __tablename__ = "appointments"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    hospital_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("hospitals.id"), nullable=False)
    doctor_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("doctors.id"), nullable=False)
    patient_profile_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("patient_profiles.id"), nullable=False)
    slot_start_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    slot_end_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="booked")
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="whatsapp")  # whatsapp | admin | walk_in
    created_by: Mapped[str] = mapped_column(UUID(as_uuid=False), nullable=True)
    cancel_reason: Mapped[str] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=0)

    doctor: Mapped["Doctor"] = relationship()
    patient_profile: Mapped["PatientProfile"] = relationship(back_populates="appointments")
    events: Mapped[list["AppointmentEvent"]] = relationship(back_populates="appointment")
    reminders: Mapped[list["Reminder"]] = relationship(back_populates="appointment")

    __table_args__ = (
        # THE critical constraint — prevents double-booking
        Index(
            "uq_active_slot",
            "doctor_id",
            "slot_start_at",
            unique=True,
            postgresql_where=text("status IN ('booked', 'checked_in', 'completed')"),
        ),
        Index("ix_appointments_hospital_slot", "hospital_id", "slot_start_at"),
        Index("ix_appointments_patient", "patient_profile_id", "slot_start_at"),
    )


class AppointmentEvent(Base):
    """Immutable audit log — one row per state transition."""
    __tablename__ = "appointment_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    appointment_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("appointments.id"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)  # created | cancelled | rescheduled | ...
    actor_id: Mapped[str] = mapped_column(UUID(as_uuid=False), nullable=True)
    actor_type: Mapped[str] = mapped_column(String(20), nullable=True)  # patient | staff | system
    payload: Mapped[dict] = mapped_column(JSON, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    appointment: Mapped["Appointment"] = relationship(back_populates="events")

    __table_args__ = (Index("ix_appt_events_appointment", "appointment_id", "occurred_at"),)


# ---------------------------------------------------------------------------
# Notifications & Reminders
# ---------------------------------------------------------------------------

class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    recipient_user_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)  # whatsapp | sms | email
    template_id: Mapped[str] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued | sent | failed | delivered
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str] = mapped_column(Text, nullable=True)
    related_appointment_id: Mapped[str] = mapped_column(UUID(as_uuid=False), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (Index("ix_notifications_status", "status", "updated_at"),)


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    appointment_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("appointments.id"), nullable=False)
    type: Mapped[str] = mapped_column(String(10), nullable=False)  # 24h | 2h
    due_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    sent: Mapped[bool] = mapped_column(Boolean, default=False)

    appointment: Mapped["Appointment"] = relationship(back_populates="reminders")

    __table_args__ = (Index("ix_reminders_due", "due_at", "sent"),)


# ---------------------------------------------------------------------------
# Conversation (WhatsApp FSM)
# ---------------------------------------------------------------------------

class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    state: Mapped[str] = mapped_column(String(50), default="START")
    context: Mapped[dict] = mapped_column(JSON, nullable=True)  # in-progress booking data
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    user: Mapped["User"] = relationship(back_populates="chat_sessions")

    __table_args__ = (Index("ix_chat_sessions_user", "user_id"),)


# ---------------------------------------------------------------------------
# Hospital config
# ---------------------------------------------------------------------------

class HospitalHoliday(Base):
    __tablename__ = "hospital_holidays"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    hospital_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("hospitals.id"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)

    __table_args__ = (UniqueConstraint("hospital_id", "date", name="uq_holiday_hospital_date"),)
