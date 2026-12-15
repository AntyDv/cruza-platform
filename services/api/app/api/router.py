from fastapi import APIRouter

from app.api.routes.health import router as health_router
from app.api.routes.territories import router as territories_router
from app.api.routes.sectors import router as sectors_router
from app.api.routes.collection_points import router as collection_points_router
from app.api.routes.sources import router as sources_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(territories_router)
api_router.include_router(sectors_router)
api_router.include_router(collection_points_router)
api_router.include_router(sources_router)

from app.api.routes.vehicles import router as vehicles_router
api_router.include_router(vehicles_router)
from app.api.routes.scenarios import router as scenarios_router
api_router.include_router(scenarios_router)
from app.api.routes.census_population import router as census_population_router
api_router.include_router(census_population_router)

from app.api.routes.census_spatial import router as census_spatial_router
api_router.include_router(census_spatial_router)