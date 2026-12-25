from collections.abc import Generator
from datetime import datetime
from app.schemas import ScheduleResponse


def _escape_ics(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def generate_ics(schedules: list[ScheduleResponse]) -> Generator[str, None, None]:
    """Stream konten file kalender iCalendar (.ics) baris demi baris."""
    yield "BEGIN:VCALENDAR\r\n"
    yield "VERSION:2.0\r\n"
    yield "PRODID:-//Constraint Scheduler//Python FastAPI//ID\r\n"
    yield "CALSCALE:GREGORIAN\r\n"

    for s in schedules:
        start_dt = datetime.combine(s.schedule_date, s.start_time).strftime("%Y%m%dT%H%M%S")
        end_dt = datetime.combine(s.schedule_date, s.end_time).strftime("%Y%m%dT%H%M%S")
        desc = f"Pengajar: {s.instructor_name} | Peserta: {s.participants}/{s.room_capacity}"
        if s.notes:
            desc += f" | Catatan: {s.notes}"

        yield "BEGIN:VEVENT\r\n"
        yield f"UID:schedule-{s.id}@constraint-scheduler.local\r\n"
        yield f"DTSTART:{start_dt}\r\n"
        yield f"DTEND:{end_dt}\r\n"
        yield f"SUMMARY:{_escape_ics(s.title)}\r\n"
        yield f"LOCATION:{_escape_ics(f'{s.room_code} - {s.room_name}')}\r\n"
        yield f"DESCRIPTION:{_escape_ics(desc)}\r\n"
        yield "END:VEVENT\r\n"

    yield "END:VCALENDAR\r\n"
