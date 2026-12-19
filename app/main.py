from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import auth, batches, fees, students, attendance, dashboard
from app.core.config import settings
from app.core.exceptions import AppError

app = FastAPI(title=settings.PROJECT_NAME)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(batches.router, prefix="/api/v1/batches", tags=["batches"])
app.include_router(students.router, prefix="/api/v1/students", tags=["students"])
app.include_router(fees.router, prefix="/api/v1/fees", tags=["fees"])
app.include_router(attendance.router, prefix="/api/v1/attendance", tags=["attendance"])
app.include_router(dashboard.router, prefix="/api/v1/dashboard", tags=["dashboard"])
