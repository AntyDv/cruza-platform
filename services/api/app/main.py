from fastapi import FastAPI

from app.api.router import api_router
from app.core.config import settings
from app.platform_dashboard import router as platform_dashboard_router

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Backend central de la plataforma CRUZA.",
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
