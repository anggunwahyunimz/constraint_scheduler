from datetime import date, time
from sqlalchemy import select
from app.database import Base, SessionLocal, engine
from app.models import Instructor, Room, Schedule, User, UserRole
from app.services.auth import hash_password

Base.metadata.create_all(bind=engine)

with SessionLocal() as db:
    if db.scalar(select(User)) is None:
        db.add_all([
            User(
                username="admin",
                full_name="Administrator",
                password_hash=hash_password("Admin123!"),
                role=UserRole.ADMIN.value,
            ),
            User(
                username="viewer",
                full_name="Tamu Viewer",
                password_hash=hash_password("Viewer123!"),
                role=UserRole.VIEWER.value,
            ),
        ])
        db.commit()
        print("Akun contoh berhasil dibuat (admin / Admin123! dan viewer / Viewer123!).")
    else:
        print("Tabel users sudah terisi; seed akun dilewati.")

    if db.scalar(select(Room)) is None:
        r1 = Room(code="LAB-A", name="Lab Komputer A", capacity=25, room_type="Lab")
        r2 = Room(code="R-201", name="Ruang Kelas 201", capacity=35, room_type="Kelas")
        r3 = Room(code="AULA", name="Aula Utama", capacity=100, room_type="Aula")
        db.add_all([r1, r2, r3])

        i1 = Instructor(name="Budi Santoso", email="budi@kampus.ac.id", department="Informatika")
        i2 = Instructor(name="Siti Aminah", email="siti@kampus.ac.id", department="Matematika")
        i3 = Instructor(name="Dimas Pratama", email="dimas@kampus.ac.id", department="Bahasa")
        db.add_all([i1, i2, i3])
        db.flush()

        today = date.today()
        db.add_all([
            Schedule(
                title="Fundamental Python",
                schedule_date=today,
                start_time=time(8, 0),
                end_time=time(10, 0),
                participants=22,
                notes="Praktik OOP & FastAPI",
                room_id=r1.id,
                instructor_id=i1.id,
            ),
            Schedule(
                title="Aljabar Linear",
                schedule_date=today,
                start_time=time(9, 0),
                end_time=time(11, 0),
                participants=30,
                notes="Bab Matriks",
                room_id=r2.id,
                instructor_id=i2.id,
            ),
            Schedule(
                title="Seminar Karier Data",
                schedule_date=today,
                start_time=time(13, 0),
                end_time=time(15, 0),
                participants=80,
                notes="Terbuka untuk umum",
                room_id=r3.id,
                instructor_id=i3.id,
            ),
        ])
        db.commit()
        print("Data contoh ruangan, pengajar, dan jadwal berhasil dimasukkan.")
    else:
        print("Data jadwal sudah terisi; seed jadwal dilewati.")
