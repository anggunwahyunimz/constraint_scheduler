from __future__ import annotations
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta


class SchedulerError(Exception):
    """Induk seluruh exception domain Constraint Scheduler."""

    status_code: int = 400

    def __init__(
        self,
        message: str,
        conflicts: list[str] | None = None,
        suggestions: list[dict] | None = None,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.conflicts = conflicts or []
        self.suggestions = suggestions or []
        self.headers = headers or {}


class UnauthorizedError(SchedulerError):
    status_code = 401


class ForbiddenError(SchedulerError):
    status_code = 403


class NotFoundError(SchedulerError):
    status_code = 404


class ConflictError(SchedulerError):
    status_code = 409


class TimeIntervalError(SchedulerError):
    status_code = 422


@dataclass(frozen=True)
class TimeInterval:
    """Rentang waktu harian dengan operator overloading untuk deteksi bentrok."""

    schedule_date: date
    start: time
    end: time

    def __post_init__(self) -> None:
        if self.start >= self.end:
            raise TimeIntervalError("Jam selesai harus lebih besar dari jam mulai.")

    @property
    def start_dt(self) -> datetime:
        return datetime.combine(self.schedule_date, self.start)

    @property
    def end_dt(self) -> datetime:
        return datetime.combine(self.schedule_date, self.end)

    @property
    def duration_minutes(self) -> int:
        return int((self.end_dt - self.start_dt).total_seconds() // 60)

    def __lt__(self, other: TimeInterval) -> bool:
        """Memungkinkan pengurutan jadwal menggunakan sorted()."""
        if not isinstance(other, TimeInterval):
            return NotImplemented
        return (self.schedule_date, self.start, self.end) < (
            other.schedule_date,
            other.start,
            other.end,
        )

    def __and__(self, other: TimeInterval) -> bool:
        """Operator '&': True jika dua rentang waktu bertumpuk (bentrok).

        Menggunakan '<' (bukan '<=') agar jadwal berurutan seperti
        08:00-09:00 dan 09:00-10:00 tetap diizinkan.
        """
        if not isinstance(other, TimeInterval):
            return NotImplemented
        if self.schedule_date != other.schedule_date:
            return False
        return self.start < other.end and other.start < self.end

    def __str__(self) -> str:
        return (
            f"{self.schedule_date.isoformat()} "
            f"{self.start.strftime('%H:%M')}-{self.end.strftime('%H:%M')} "
            f"({self.duration_minutes} mnt)"
        )

    @classmethod
    def from_minutes(cls, schedule_date: date, start_min: int, end_min: int) -> TimeInterval:
        """Bangun TimeInterval dari menit sejak pukul 00:00."""
        base = datetime.combine(schedule_date, time(0, 0))
        return cls(
            schedule_date=schedule_date,
            start=(base + timedelta(minutes=start_min)).time(),
            end=(base + timedelta(minutes=end_min)).time(),
        )
