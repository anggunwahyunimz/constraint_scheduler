# Constraint Scheduler (Anti-Bentrok Jadwal)

Aplikasi web penjadwalan berbasis **FastAPI + Pydantic v2 + SQLAlchemy 2.x + SQLite** dengan fitur **CRUD penuh** (Pengajar, Ruangan, Jadwal), deteksi bentrok otomatis menggunakan *operator overloading*, rekomendasi slot kosong berbasis *generator* (`yield`), ekspor kalender `.ics`, serta autentikasi **JWT + HttpOnly Cookie** dengan dua peran (**Admin** dan **Viewer**).

## Fitur Utama

- **CRUD Penuh 3 Entitas:** Pengajar, Ruangan, dan Jadwal.
- **Anti-Bentrok Otomatis:** Menolak bentrok ruangan, bentrok pengajar, kapasitas ruangan kurang, penghapusan ruangan/pengajar yang masih terpakai, serta penyusutan kapasitas di bawah peserta jadwal aktif (`HTTP 409`).
- **Rekomendasi Slot Kosong:** Menghasilkan alternatif jam kosong secara bertahap menggunakan Python generator (`yield`).
- **Ekspor Kalender `.ics`:** Streaming file iCalendar standar untuk diimpor ke Google Calendar/Outlook.
- **Autentikasi & RBAC:** JWT (`PyJWT`) + cookie `HttpOnly` (`SameSite=Lax`) + Bearer token untuk Swagger `/docs`, password di-hash dengan `bcrypt`.
  - **Admin:** Akses penuh CRUD dan baca/ekspor.
  - **Viewer:** Hanya baca, filter, cari slot kosong, dan ekspor `.ics` (`POST`/`PUT`/`DELETE` ditolak `403 Forbidden`).
- **Pengujian Otomatis:** Suite `pytest` dengan SQLite in-memory.

## Struktur Folder

```text
constraint_scheduler/
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── ics_export.py
│   │   ├── interval.py
│   │   └── scheduler.py
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── instructors.py
│   │   ├── rooms.py
│   │   └── schedules.py
│   ├── templates/
│   │   └── index.html
│   └── static/
│       └── app.js
├── tests/
│   └── test_scheduler.py
├── .env.example
├── .gitignore
├── requirements.txt
├── seed.py
└── README.md
```

## Cara Menjalankan di Visual Studio Code (Windows PowerShell)

1. Buat dan aktifkan virtual environment, lalu pasang dependensi:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Salin `.env.example` menjadi `.env`, lalu isi `JWT_SECRET_KEY` dengan nilai acak:
   ```powershell
   Copy-Item .env.example .env
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```
3. Isi data awal & akun contoh:
   ```powershell
   python seed.py
   ```
   - Admin: `admin` / `Admin123!`
   - Viewer: `viewer` / `Viewer123!`
4. Jalankan pengujian otomatis:
   ```powershell
   pytest -v
   ```
5. Jalankan server pengembangan:
   ```powershell
   uvicorn app.main:app --reload
   ```
   - Aplikasi Web: `http://127.0.0.1:8000`
   - Swagger API Docs: `http://127.0.0.1:8000/docs` (gunakan tombol **Authorize** untuk mencoba endpoint dengan JWT Bearer).

## Ringkasan Endpoint API

| Method & Path | Akses | Keterangan |
| --- | --- | --- |
| `POST /api/auth/login` | Publik | Login dan set cookie `HttpOnly` JWT |
| `POST /api/auth/token` | Publik | OAuth2 form token untuk Swagger `/docs` |
| `POST /api/auth/register` | Publik | Registrasi mandiri (selalu peran `viewer`) |
| `POST /api/auth/logout` | Publik | Hapus cookie sesi |
| `GET /api/auth/me` | Login | Profil pengguna aktif |
| `GET /api/instructors`, `/api/rooms`, `/api/schedules` | Login | Daftar & filter data |
| `GET /api/schedules/summary`, `/suggestions`, `/export/ics` | Login | Ringkasan, slot kosong, ekspor `.ics` |
| `POST` / `PUT` / `DELETE` (`/instructors`, `/rooms`, `/schedules`) | **Admin** | Operasi tulis CRUD |
