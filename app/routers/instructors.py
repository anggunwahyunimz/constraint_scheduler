from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import InstructorCreate, InstructorResponse, InstructorUpdate
from app.services import scheduler
from app.services.auth import get_current_user, require_admin

router = APIRouter(prefix="/api/instructors", tags=["Instructors"])


@router.get("", response_model=list[InstructorResponse])
def api_list_instructors(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return scheduler.list_instructors(db)


@router.post("", response_model=InstructorResponse, status_code=status.HTTP_201_CREATED)
def api_create_instructor(
    payload: InstructorCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return scheduler.create_instructor(db, payload)


@router.put("/{instructor_id}", response_model=InstructorResponse)
def api_update_instructor(
    instructor_id: int,
    payload: InstructorUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return scheduler.update_instructor(db, instructor_id, payload)


@router.delete("/{instructor_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_instructor(
    instructor_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    scheduler.delete_instructor(db, instructor_id)
