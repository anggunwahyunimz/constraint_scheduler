import re
from datetime import date, time
from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_REGEX = re.compile(r"^[a-z0-9_.-]{3,50}$")
# TODO (Hands-On Lab — Sesi 120m):
# Tambahkan pola regex kode ruangan: hanya huruf besar, angka, dan tanda hubung
# sepanjang 2-40 karakter, misalnya: ROOM_CODE_REGEX = re.compile(r"^[A-Z0-9-]{2,40}$")
ROOM_TYPES = {"Kelas", "Lab", "Aula", "Rapat"}


class InstructorBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., max_length=150)
    department: str = Field(default="Umum", min_length=2, max_length=80)

    @field_validator("name", "department")
    @classmethod
    def strip_text(cls, v: str) -> str:
        cleaned = " ".join(v.split())
        if not cleaned:
            raise ValueError("Teks tidak boleh kosong.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not EMAIL_REGEX.fullmatch(cleaned):
            raise ValueError("Format email tidak valid.")
        return cleaned


class InstructorCreate(InstructorBase):
    pass


class InstructorUpdate(InstructorBase):
    pass


class InstructorResponse(InstructorBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    schedule_count: int = 0


class RoomBase(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=120)
    capacity: int = Field(..., ge=1, le=2000)
    room_type: str = Field(default="Kelas")

    @field_validator("code")
    @classmethod
    def normalize_code(cls, v: str) -> str:
        cleaned = v.strip().upper()
        if not cleaned:
            raise ValueError("Kode ruangan tidak boleh kosong.")
        # TODO (Hands-On Lab — Sesi 120m):
        # Perketat validasi kode ruangan menggunakan ROOM_CODE_REGEX.fullmatch(cleaned)
        # agar input seperti "lab 1!" ditolak dengan ValueError (HTTP 422).
        return cleaned

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = " ".join(v.split())
        if not cleaned:
            raise ValueError("Nama ruangan tidak boleh kosong.")
        return cleaned

    @field_validator("room_type")
    @classmethod
    def check_room_type(cls, v: str) -> str:
        if v not in ROOM_TYPES:
            raise ValueError(f"Jenis ruangan harus salah satu dari: {', '.join(sorted(ROOM_TYPES))}.")
        return v


class RoomCreate(RoomBase):
    pass


class RoomUpdate(RoomBase):
    pass


class RoomResponse(RoomBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    schedule_count: int = 0


class ScheduleBase(BaseModel):
    title: str = Field(..., min_length=2, max_length=150)
    schedule_date: date
    start_time: time
    end_time: time
    participants: int = Field(default=1, ge=1, le=2000)
    notes: str = Field(default="", max_length=500)
    room_id: int = Field(..., ge=1)
    instructor_id: int = Field(..., ge=1)

    @field_validator("title", "notes")
    @classmethod
    def clean_text(cls, v: str) -> str:
        return " ".join(v.split())

    @model_validator(mode="after")
    def check_time_range(self) -> "ScheduleBase":
        if self.start_time >= self.end_time:
            raise ValueError("Jam selesai harus lebih besar dari jam mulai.")
        return self


class ScheduleCreate(ScheduleBase):
    pass


class ScheduleUpdate(ScheduleBase):
    pass


class ScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    schedule_date: date
    start_time: time
    end_time: time
    duration_minutes: int
    participants: int
    notes: str
    room_id: int
    room_code: str
    room_name: str
    room_capacity: int
    instructor_id: int
    instructor_name: str

    @field_serializer("start_time", "end_time")
    def format_time(self, v: time) -> str:
        return v.strftime("%H:%M")


class SlotSuggestion(BaseModel):
    schedule_date: date
    start_time: str
    end_time: str
    duration_minutes: int


class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=72)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not USERNAME_REGEX.fullmatch(cleaned):
            raise ValueError(
                "Username hanya boleh huruf kecil, angka, titik, underscore, atau strip (3-50 karakter)."
            )
        return cleaned

    @field_validator("full_name")
    @classmethod
    def strip_full_name(cls, v: str) -> str:
        cleaned = " ".join(v.split())
        if len(cleaned) < 2:
            raise ValueError("Nama lengkap minimal 2 karakter.")
        return cleaned

    @field_validator("password")
    @classmethod
    def check_password_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password maksimal 72 byte.")
        return v


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=72)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    full_name: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
