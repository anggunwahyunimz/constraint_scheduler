from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.database import Base, engine
from app.routers import auth, instructors, rooms, schedules
from app.services.interval import SchedulerError

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Constraint Scheduler (Anti-Bentrok Jadwal)",
    description="Aplikasi web penjadwalan CRUD penuh dengan JWT RBAC (Admin/Viewer), deteksi bentrok, dan ekspor .ics.",
    version="1.1.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app.include_router(auth.router)
app.include_router(instructors.router)
app.include_router(rooms.router)
app.include_router(schedules.router)


@app.exception_handler(SchedulerError)
async def scheduler_error_handler(_request: Request, exc: SchedulerError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        headers=exc.headers,
        content={
            "message": exc.message,
            "conflicts": exc.conflicts,
            "suggestions": exc.suggestions,
        },
    )


@app.get("/", include_in_schema=False)
def render_index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")
