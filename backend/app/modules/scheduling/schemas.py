from pydantic import BaseModel
from typing import Optional
from datetime import time, datetime


class WeeklyScheduleEntry(BaseModel):
    weekday: int          # 0=Mon .. 6=Sun
    start_time: time
    end_time: time
    slot_minutes: int = 15


class ScheduleSet(BaseModel):
    effective_from: str   # YYYY-MM-DD
    entries: list[WeeklyScheduleEntry]


class OverrideCreate(BaseModel):
    date: str             # YYYY-MM-DD
    is_blocked: bool = False
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    reason: Optional[str] = None


class SlotOut(BaseModel):
    slot_start_at: datetime
    slot_end_at: datetime
