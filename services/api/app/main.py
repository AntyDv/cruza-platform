from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.api.router import api_router
from app.core.config import settings
from app.platform_dashboard import router as platform_dashboard_router

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Backend central de la plataforma CRUZA.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PATCH", "PUT", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(
    api_router,
    prefix=settings.api_v1_prefix,
)


@app.get("/", tags=["root"])
def root():
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
    }


app.include_router(platform_dashboard_router, prefix=settings.api_v1_prefix)


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    fields = [".".join(map(str, e["loc"])) for e in exc.errors()]
    return JSONResponse(
        {"detail": "Datos inválidos en " + ", ".join(fields[:8])}, status_code=422
    )


@app.exception_handler(IntegrityError)
async def conflict(request: Request, exc: IntegrityError):
    return JSONResponse(
        {"detail": "El registro ya existe o entra en conflicto con otra operación"},
        status_code=409,
    )


@app.exception_handler(SQLAlchemyError)
async def unavailable(request: Request, exc: SQLAlchemyError):
    return JSONResponse({"detail": "Servicio de datos no disponible"}, status_code=503)


@app.middleware("http")
async def privacy(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response
