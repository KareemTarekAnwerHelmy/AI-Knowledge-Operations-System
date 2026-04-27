from fastapi import APIRouter

api_router = APIRouter(prefix="/api")

# Import and include sub-routers — these will be populated in Phases 1-4
# Lazy imports to avoid circular dependencies at module load time


def register_routes():
    """Register all API v1 route modules. Called once at app startup."""
    from app.api.v1 import ingest, documents, ai  # noqa: F401

    api_router.include_router(ingest.router, prefix="/ingest", tags=["Ingestion"])
    api_router.include_router(documents.router, prefix="/docs", tags=["Documents"])
    api_router.include_router(ai.router, prefix="/ai", tags=["AI"])
