from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import RoomCreate, RoomResponse, RoomUpdate
from app.services import scheduler
from app.services.auth import get_current_user, require_admin

router = APIRouter(prefix="/api/rooms", tags=["Rooms"])


@router.get("", response_model=list[RoomResponse])
def api_list_rooms(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return scheduler.list_rooms(db)


@router.post("", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
def api_create_room(
    payload: RoomCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return scheduler.create_room(db, payload)


@router.put("/{room_id}", response_model=RoomResponse)
def api_update_room(
    room_id: int,
    payload: RoomUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return scheduler.update_room(db, room_id, payload)


@router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_room(
    room_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    scheduler.delete_room(db, room_id)
