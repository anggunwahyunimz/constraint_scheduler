from datetime import date, time
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import User, UserRole
from app.services.auth import hash_password
from app.services.interval import TimeInterval, TimeIntervalError


@pytest.fixture()
def client():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(Engine, "connect")
    def _fk_on(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    with TestingSession() as db:
        db.add_all([
            User(
                username="admin",
                full_name="Admin Uji",
                password_hash=hash_password("Admin123!"),
                role=UserRole.ADMIN.value,
            ),
            User(
                username="viewer",
                full_name="Viewer Uji",
                password_hash=hash_password("Viewer123!"),
                role=UserRole.VIEWER.value,
            ),
        ])
        db.commit()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


def login_bearer(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/api/auth/token", data={"username": username, "password": password})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_interval_overlap_dan_berurutan():
    d = date(2026, 12, 28)
    pagi = TimeInterval(d, time(8, 0), time(10, 0))
    tumpang = TimeInterval(d, time(9, 30), time(11, 0))
    lanjutan = TimeInterval(d, time(10, 0), time(12, 0))

    assert (pagi & tumpang) is True
    assert (pagi & lanjutan) is False


def test_interval_tidak_valid():
    with pytest.raises(TimeIntervalError):
        TimeInterval(date(2026, 12, 28), time(10, 0), time(9, 0))


def test_akses_tanpa_login_dan_token_palsu_ditolak(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/schedules").status_code == 401
    assert client.get("/api/schedules/export/ics").status_code == 401

    bad_headers = {"Authorization": "Bearer token.palsu.tidakvalid"}
    assert client.get("/api/schedules", headers=bad_headers).status_code == 401

    wrong_pw = client.post("/api/auth/login", json={"username": "admin", "password": "salah"})
    assert wrong_pw.status_code == 401


def test_registrasi_mandiri_selalu_viewer(client):
    resp = client.post(
        "/api/auth/register",
        json={
            "username": "tamu_baru",
            "full_name": "Tamu Baru",
            "password": "Password123!",
            "role": "admin",
        },
    )
    assert resp.status_code == 201
    assert resp.json()["role"] == "viewer"


def test_login_cookie_dan_logout(client):
    login = client.post("/api/auth/login", json={"username": "viewer", "password": "Viewer123!"})
    assert login.status_code == 200
    assert "access_token" in client.cookies
    assert client.get("/api/auth/me").status_code == 200

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_rbac_viewer_hanya_baca_dan_ekspor_ics(client):
    admin_headers = login_bearer(client, "admin", "Admin123!")
    viewer_headers = login_bearer(client, "viewer", "Viewer123!")

    r = client.post(
        "/api/rooms",
        json={"code": "lab-1", "name": "Lab 1", "capacity": 20, "room_type": "Lab"},
        headers=admin_headers,
    )
    i = client.post(
        "/api/instructors",
        json={"name": "Andi", "email": "andi@test.id", "department": "TI"},
        headers=admin_headers,
    )
    room_id, inst_id = r.json()["id"], i.json()["id"]

    s = client.post(
        "/api/schedules",
        json={
            "title": "Python Dasar",
            "schedule_date": "2026-12-28",
            "start_time": "08:00",
            "end_time": "10:00",
            "participants": 15,
            "room_id": room_id,
            "instructor_id": inst_id,
        },
        headers=admin_headers,
    )
    sid = s.json()["id"]

    assert client.get("/api/rooms", headers=viewer_headers).status_code == 200
    assert client.get("/api/instructors", headers=viewer_headers).status_code == 200
    assert client.get("/api/schedules", headers=viewer_headers).status_code == 200
    assert client.get("/api/schedules/summary", headers=viewer_headers).status_code == 200
    assert client.get(f"/api/schedules/{sid}", headers=viewer_headers).status_code == 200
    assert (
        client.get(
            f"/api/schedules/suggestions?target_date=2026-12-28&duration_minutes=60&room_id={room_id}&instructor_id={inst_id}",
            headers=viewer_headers,
        ).status_code
        == 200
    )
    ics = client.get("/api/schedules/export/ics", headers=viewer_headers)
    assert ics.status_code == 200
    assert "BEGIN:VCALENDAR" in ics.text

    assert (
        client.post(
            "/api/rooms",
            json={"code": "lab-2", "name": "Lab 2", "capacity": 20, "room_type": "Lab"},
            headers=viewer_headers,
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/rooms/{room_id}",
            json={"code": "LAB-1", "name": "Lab Edit", "capacity": 25, "room_type": "Lab"},
            headers=viewer_headers,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/rooms/{room_id}", headers=viewer_headers).status_code == 403
    assert (
        client.post(
            "/api/instructors",
            json={"name": "Budi", "email": "budi@test.id", "department": "TI"},
            headers=viewer_headers,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/instructors/{inst_id}", headers=viewer_headers).status_code == 403
    assert (
        client.post(
            "/api/schedules",
            json={
                "title": "Ilegal",
                "schedule_date": "2026-12-28",
                "start_time": "13:00",
                "end_time": "14:00",
                "participants": 5,
                "room_id": room_id,
                "instructor_id": inst_id,
            },
            headers=viewer_headers,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/schedules/{sid}", headers=viewer_headers).status_code == 403


def test_crud_lengkap_admin_anti_bentrok_dan_self_update(client):
    headers = login_bearer(client, "admin", "Admin123!")

    r = client.post(
        "/api/rooms",
        json={"code": "lab-1", "name": "Lab 1", "capacity": 20, "room_type": "Lab"},
        headers=headers,
    )
    assert r.status_code == 201
    room_id = r.json()["id"]

    i = client.post(
        "/api/instructors",
        json={"name": "Andi", "email": "andi@test.id", "department": "TI"},
        headers=headers,
    )
    assert i.status_code == 201
    inst_id = i.json()["id"]

    s1 = client.post(
        "/api/schedules",
        json={
            "title": "Python Dasar",
            "schedule_date": "2026-12-28",
            "start_time": "08:00",
            "end_time": "10:00",
            "participants": 18,
            "room_id": room_id,
            "instructor_id": inst_id,
        },
        headers=headers,
    )
    assert s1.status_code == 201
    sid = s1.json()["id"]

    bentrok = client.post(
        "/api/schedules",
        json={
            "title": "Python Lanjutan",
            "schedule_date": "2026-12-28",
            "start_time": "09:00",
            "end_time": "11:00",
            "participants": 10,
            "room_id": room_id,
            "instructor_id": inst_id,
        },
        headers=headers,
    )
    assert bentrok.status_code == 409
    assert len(bentrok.json()["suggestions"]) > 0

    edit = client.put(
        f"/api/schedules/{sid}",
        json={
            "title": "Python Dasar Revisi",
            "schedule_date": "2026-12-28",
            "start_time": "08:00",
            "end_time": "10:00",
            "participants": 18,
            "room_id": room_id,
            "instructor_id": inst_id,
        },
        headers=headers,
    )
    assert edit.status_code == 200
    assert edit.json()["title"] == "Python Dasar Revisi"

    shrink = client.put(
        f"/api/rooms/{room_id}",
        json={"code": "LAB-1", "name": "Lab 1", "capacity": 10, "room_type": "Lab"},
        headers=headers,
    )
    assert shrink.status_code == 409
    assert client.delete(f"/api/rooms/{room_id}", headers=headers).status_code == 409

    ics = client.get("/api/schedules/export/ics", headers=headers)
    assert ics.status_code == 200
    assert "Python Dasar Revisi" in ics.text

    assert client.delete(f"/api/schedules/{sid}", headers=headers).status_code == 204
    assert client.delete(f"/api/rooms/{room_id}", headers=headers).status_code == 204
