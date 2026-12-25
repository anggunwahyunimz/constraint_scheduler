from datetime import date
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import ScheduleCreate, ScheduleResponse, ScheduleUpdate, SlotSuggestion
from app.services import ics_export, scheduler
from app.services.auth import get_current_user, require_admin

router = APIRouter(prefix="/api/schedules", tags=["Schedules"])


@router.get("/summary")
def api_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return scheduler.get_summary(db)


@router.get("/suggestions", response_model=list[SlotSuggestion])
def api_suggestions(
    target_date: date,
    duration_minutes: int = Query(..., ge=15, le=840),
    room_id: int = Query(..., ge=1),
    instructor_id: int = Query(..., ge=1),
    exclude_schedule_id: int | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    scheduler.get_room(db, room_id)
    scheduler.get_instructor(db, instructor_id)
    return list(
        scheduler.iter_free_slots(
            db,
            target_date=target_date,
            duration_minutes=duration_minutes,
            room_id=room_id,
            instructor_id=instructor_id,
            exclude_schedule_id=exclude_schedule_id,
            limit=6,
        )
    )


@router.get("/export/ics")
def api_export_ics(
    target_date: date | None = None,
    room_id: int | None = None,
    instructor_id: int | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    schedules = scheduler.list_schedules(db, target_date, room_id, instructor_id)
    return StreamingResponse(
        ics_export.generate_ics(schedules),
        media_type="text/calendar",
        headers={"Content-Disposition": 'attachment; filename="jadwal.ics"'},
    )


@router.get("", response_model=list[ScheduleResponse])
def api_list_schedules(
    target_date: date | None = None,
    room_id: int | None = None,
    instructor_id: int | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return scheduler.list_schedules(db, target_date, room_id, instructor_id, search)


@router.get("/{schedule_id}", response_model=ScheduleResponse)
def api_get_schedule(
    schedule_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return scheduler.get_schedule(db, schedule_id)


@router.post("", response_model=ScheduleResponse, status_code=status.HTTP_201_CREATED)
def api_create_schedule(
    payload: ScheduleCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return scheduler.create_schedule(db, payload)


@router.put("/{schedule_id}", response_model=ScheduleResponse)
def api_update_schedule(
    schedule_id: int,
    payload: ScheduleUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return scheduler.update_schedule(db, schedule_id, payload)


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_schedule(
    schedule_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    scheduler.delete_schedule(db, schedule_id)
