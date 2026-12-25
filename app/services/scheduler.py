from collections.abc import Generator
from datetime import date
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models import Instructor, Room, Schedule
from app.schemas import (
    InstructorCreate,
    InstructorResponse,
    InstructorUpdate,
    RoomCreate,
    RoomResponse,
    RoomUpdate,
    ScheduleCreate,
    ScheduleResponse,
    ScheduleUpdate,
)
from app.services.interval import ConflictError, NotFoundError, TimeInterval

WORKDAY_START_MIN = 7 * 60  # 07:00
WORKDAY_END_MIN = 21 * 60  # 21:00
SLOT_STEP_MIN = 30


def _to_schedule_response(row: Schedule) -> ScheduleResponse:
    interval = TimeInterval(row.schedule_date, row.start_time, row.end_time)
    return ScheduleResponse(
        id=row.id,
        title=row.title,
        schedule_date=row.schedule_date,
        start_time=row.start_time,
        end_time=row.end_time,
        duration_minutes=interval.duration_minutes,
        participants=row.participants,
        notes=row.notes,
        room_id=row.room_id,
        room_code=row.room.code,
        room_name=row.room.name,
        room_capacity=row.room.capacity,
        instructor_id=row.instructor_id,
        instructor_name=row.instructor.name,
    )


# ==================== CRUD PENGAJAR ====================
def list_instructors(db: Session) -> list[InstructorResponse]:
    counts = dict(
        db.execute(
            select(Schedule.instructor_id, func.count(Schedule.id)).group_by(Schedule.instructor_id)
        ).all()
    )
    rows = db.scalars(select(Instructor).order_by(Instructor.name)).all()
    return [
        InstructorResponse(
            id=r.id,
            name=r.name,
            email=r.email,
            department=r.department,
            schedule_count=counts.get(r.id, 0),
        )
        for r in rows
    ]


def get_instructor(db: Session, instructor_id: int) -> Instructor:
    inst = db.get(Instructor, instructor_id)
    if not inst:
        raise NotFoundError(f"Pengajar dengan ID {instructor_id} tidak ditemukan.")
    return inst


def create_instructor(db: Session, payload: InstructorCreate) -> InstructorResponse:
    exists = db.scalar(select(Instructor).where(Instructor.email == payload.email))
    if exists:
        raise ConflictError(f"Email '{payload.email}' sudah terdaftar.")
    inst = Instructor(**payload.model_dump())
    db.add(inst)
    db.commit()
    db.refresh(inst)
    return InstructorResponse(
        id=inst.id,
        name=inst.name,
        email=inst.email,
        department=inst.department,
        schedule_count=0,
    )


def update_instructor(db: Session, instructor_id: int, payload: InstructorUpdate) -> InstructorResponse:
    inst = get_instructor(db, instructor_id)
    dup = db.scalar(
        select(Instructor).where(
            Instructor.email == payload.email,
            Instructor.id != instructor_id,
        )
    )
    if dup:
        raise ConflictError(f"Email '{payload.email}' sudah digunakan pengajar lain.")
    for key, val in payload.model_dump().items():
        setattr(inst, key, val)
    db.commit()
    db.refresh(inst)
    count = db.scalar(select(func.count(Schedule.id)).where(Schedule.instructor_id == inst.id)) or 0
    return InstructorResponse(
        id=inst.id,
        name=inst.name,
        email=inst.email,
        department=inst.department,
        schedule_count=count,
    )


def delete_instructor(db: Session, instructor_id: int) -> None:
    inst = get_instructor(db, instructor_id)
    used = db.scalar(select(func.count(Schedule.id)).where(Schedule.instructor_id == inst.id)) or 0
    if used > 0:
        raise ConflictError(
            f"Pengajar '{inst.name}' tidak dapat dihapus karena masih memiliki {used} jadwal aktif."
        )
    db.delete(inst)
    db.commit()


# ==================== CRUD RUANGAN ====================
def list_rooms(db: Session) -> list[RoomResponse]:
    counts = dict(
        db.execute(
            select(Schedule.room_id, func.count(Schedule.id)).group_by(Schedule.room_id)
        ).all()
    )
    rows = db.scalars(select(Room).order_by(Room.code)).all()
    return [
        RoomResponse(
            id=r.id,
            code=r.code,
            name=r.name,
            capacity=r.capacity,
            room_type=r.room_type,
            schedule_count=counts.get(r.id, 0),
        )
        for r in rows
    ]


def get_room(db: Session, room_id: int) -> Room:
    room = db.get(Room, room_id)
    if not room:
        raise NotFoundError(f"Ruangan dengan ID {room_id} tidak ditemukan.")
    return room


def create_room(db: Session, payload: RoomCreate) -> RoomResponse:
    exists = db.scalar(select(Room).where(Room.code == payload.code))
    if exists:
        raise ConflictError(f"Kode ruangan '{payload.code}' sudah terdaftar.")
    room = Room(**payload.model_dump())
    db.add(room)
    db.commit()
    db.refresh(room)
    return RoomResponse(
        id=room.id,
        code=room.code,
        name=room.name,
        capacity=room.capacity,
        room_type=room.room_type,
        schedule_count=0,
    )


def update_room(db: Session, room_id: int, payload: RoomUpdate) -> RoomResponse:
    room = get_room(db, room_id)
    dup = db.scalar(select(Room).where(Room.code == payload.code, Room.id != room_id))
    if dup:
        raise ConflictError(f"Kode ruangan '{payload.code}' sudah digunakan ruangan lain.")

    max_participants = db.scalar(
        select(func.max(Schedule.participants)).where(Schedule.room_id == room.id)
    )
    if max_participants is not None and payload.capacity < max_participants:
        raise ConflictError(
            f"Kapasitas tidak boleh diturunkan ke {payload.capacity} karena ada jadwal aktif "
            f"dengan {max_participants} peserta di ruangan {room.code}."
        )

    for key, val in payload.model_dump().items():
        setattr(room, key, val)
    db.commit()
    db.refresh(room)
    count = db.scalar(select(func.count(Schedule.id)).where(Schedule.room_id == room.id)) or 0
    return RoomResponse(
        id=room.id,
        code=room.code,
        name=room.name,
        capacity=room.capacity,
        room_type=room.room_type,
        schedule_count=count,
    )


def delete_room(db: Session, room_id: int) -> None:
    room = get_room(db, room_id)
    used = db.scalar(select(func.count(Schedule.id)).where(Schedule.room_id == room.id)) or 0
    if used > 0:
        raise ConflictError(
            f"Ruangan '{room.code}' tidak dapat dihapus karena masih dipakai oleh {used} jadwal aktif."
        )
    db.delete(room)
    db.commit()


# ==================== CONSTRAINT ENGINE & GENERATOR ====================
def _load_related_schedules(
    db: Session,
    target_date: date,
    room_id: int,
    instructor_id: int,
    exclude_schedule_id: int | None = None,
) -> list[Schedule]:
    stmt = (
        select(Schedule)
        .options(joinedload(Schedule.room), joinedload(Schedule.instructor))
        .where(
            Schedule.schedule_date == target_date,
            or_(Schedule.room_id == room_id, Schedule.instructor_id == instructor_id),
        )
    )
    if exclude_schedule_id is not None:
        stmt = stmt.where(Schedule.id != exclude_schedule_id)
    return list(db.scalars(stmt).all())


def iter_free_slots(
    db: Session,
    target_date: date,
    duration_minutes: int,
    room_id: int,
    instructor_id: int,
    exclude_schedule_id: int | None = None,
    limit: int = 5,
) -> Generator[dict, None, None]:
    """Hasilkan rekomendasi slot kosong secara bertahap (lazy generator)."""
    if duration_minutes <= 0 or duration_minutes > (WORKDAY_END_MIN - WORKDAY_START_MIN):
        return

    related = _load_related_schedules(db, target_date, room_id, instructor_id, exclude_schedule_id)
    busy_intervals = [TimeInterval(r.schedule_date, r.start_time, r.end_time) for r in related]

    # TODO (Live-Coding #2 — Sesi 120m):
    # 1. Siapkan counter `yielded = 0` dan `last_start = WORKDAY_END_MIN - duration_minutes`.
    # 2. Lakukan loop `for start_min in range(WORKDAY_START_MIN, last_start + 1, SLOT_STEP_MIN):`
    # 3. Buat kandidat `candidate = TimeInterval.from_minutes(target_date, start_min, start_min + duration_minutes)`.
    # 4. Jika tidak bertumpuk dengan `busy_intervals` (gunakan operator `&` dan `any()`):
    #    yield dict berisi keys: "schedule_date" (isoformat), "start_time" ("%H:%M"),
    #    "end_time" ("%H:%M"), dan "duration_minutes".
    # 5. Tambah `yielded += 1`, lalu `if yielded >= limit: return` agar berhenti secara lazy.
    raise NotImplementedError(
        "TODO Live-Coding #2: lengkapi loop generator di iter_free_slots()."
    )


def validate_constraints(
    db: Session,
    interval: TimeInterval,
    participants: int,
    room_id: int,
    instructor_id: int,
    exclude_schedule_id: int | None = None,
) -> tuple[Room, Instructor]:
    room = get_room(db, room_id)
    instructor = get_instructor(db, instructor_id)

    conflicts: list[str] = []
    if participants > room.capacity:
        alt_rooms = [
            f"{r.code} (kapasitas {r.capacity})"
            for r in db.scalars(
                select(Room).where(Room.capacity >= participants).order_by(Room.capacity)
            ).all()
        ]
        hint = f" Ruangan memadai: {', '.join(alt_rooms)}." if alt_rooms else " Belum ada ruangan cukup besar."
        conflicts.append(
            f"Kapasitas ruangan {room.code} hanya {room.capacity}, tidak cukup untuk {participants} peserta.{hint}"
        )

    related = _load_related_schedules(
        db,
        interval.schedule_date,
        room_id,
        instructor_id,
        exclude_schedule_id=exclude_schedule_id,
    )
    for row in related:
        existing_interval = TimeInterval(row.schedule_date, row.start_time, row.end_time)
        if interval & existing_interval:
            if row.room_id == room_id:
                conflicts.append(
                    f"Ruangan {room.code} bentrok dengan '{row.title}' ({existing_interval})."
                )
            if row.instructor_id == instructor_id:
                conflicts.append(
                    f"Pengajar {instructor.name} bentrok dengan '{row.title}' di {row.room.code} ({existing_interval})."
                )

    if conflicts:
        suggestions = list(
            iter_free_slots(
                db,
                interval.schedule_date,
                interval.duration_minutes,
                room_id,
                instructor_id,
                exclude_schedule_id=exclude_schedule_id,
                limit=5,
            )
        )
        raise ConflictError(
            message="Jadwal melanggar constraint dan tidak dapat disimpan.",
            conflicts=conflicts,
            suggestions=suggestions,
        )

    return room, instructor


# ==================== CRUD JADWAL ====================
def list_schedules(
    db: Session,
    target_date: date | None = None,
    room_id: int | None = None,
    instructor_id: int | None = None,
    search: str | None = None,
) -> list[ScheduleResponse]:
    stmt = select(Schedule).options(joinedload(Schedule.room), joinedload(Schedule.instructor))
    if target_date is not None:
        stmt = stmt.where(Schedule.schedule_date == target_date)
    if room_id is not None:
        stmt = stmt.where(Schedule.room_id == room_id)
    if instructor_id is not None:
        stmt = stmt.where(Schedule.instructor_id == instructor_id)
    if search:
        kw = f"%{search.strip()}%"
        stmt = stmt.where(or_(Schedule.title.ilike(kw), Schedule.notes.ilike(kw)))

    rows = list(db.scalars(stmt).all())
    rows.sort(key=lambda r: TimeInterval(r.schedule_date, r.start_time, r.end_time))
    return [_to_schedule_response(r) for r in rows]


def get_schedule(db: Session, schedule_id: int) -> ScheduleResponse:
    stmt = (
        select(Schedule)
        .options(joinedload(Schedule.room), joinedload(Schedule.instructor))
        .where(Schedule.id == schedule_id)
    )
    row = db.scalar(stmt)
    if not row:
        raise NotFoundError(f"Jadwal dengan ID {schedule_id} tidak ditemukan.")
    return _to_schedule_response(row)


def create_schedule(db: Session, payload: ScheduleCreate) -> ScheduleResponse:
    interval = TimeInterval(payload.schedule_date, payload.start_time, payload.end_time)
    validate_constraints(
        db,
        interval=interval,
        participants=payload.participants,
        room_id=payload.room_id,
        instructor_id=payload.instructor_id,
    )
    row = Schedule(**payload.model_dump())
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Jadwal duplikat terdeteksi pada database.") from exc
    return get_schedule(db, row.id)


def update_schedule(db: Session, schedule_id: int, payload: ScheduleUpdate) -> ScheduleResponse:
    row = db.get(Schedule, schedule_id)
    if not row:
        raise NotFoundError(f"Jadwal dengan ID {schedule_id} tidak ditemukan.")

    interval = TimeInterval(payload.schedule_date, payload.start_time, payload.end_time)
    validate_constraints(
        db,
        interval=interval,
        participants=payload.participants,
        room_id=payload.room_id,
        instructor_id=payload.instructor_id,
        exclude_schedule_id=schedule_id,
    )
    for key, val in payload.model_dump().items():
        setattr(row, key, val)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Perubahan menimbulkan duplikat jadwal pada database.") from exc
    return get_schedule(db, row.id)


def delete_schedule(db: Session, schedule_id: int) -> None:
    row = db.get(Schedule, schedule_id)
    if not row:
        raise NotFoundError(f"Jadwal dengan ID {schedule_id} tidak ditemukan.")
    db.delete(row)
    db.commit()


def get_summary(db: Session) -> dict:
    rows = db.scalars(select(Schedule)).all()
    unique_rooms = {r.room_id for r in rows}
    unique_instructors = {r.instructor_id for r in rows}
    return {
        "total_schedules": len(rows),
        "active_rooms": len(unique_rooms),
        "active_instructors": len(unique_instructors),
        "total_participants": sum(r.participants for r in rows),
    }
