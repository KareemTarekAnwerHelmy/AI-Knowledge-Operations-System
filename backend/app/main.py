import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.core.settings import settings
from app.api.v1.router import api_router, register_routes
from app.core.redis import RateLimiter


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown hooks."""
    logger = logging.getLogger("aiops")
    logger.info("Starting AI Knowledge Operations System")
    yield
    logger.info("Shutting down AI Knowledge Operations System")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="Production-grade RAG platform for document ingestion, intelligent querying, and proactive AI insights.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    # Basic rate limiting (e.g., 100 requests per 60 seconds)
    ip = request.client.host if request.client else "127.0.0.1"
    
    # Exclude health check from rate limiting
    if request.url.path != "/health":
        if RateLimiter.is_rate_limited(ip, limit=100, window=60):
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded. Please try again later."}
            )
            
    response = await call_next(request)
    return response

# Register routes BEFORE including the router
register_routes()
app.include_router(api_router)


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint for Docker and load balancer probes."""
    return {"status": "healthy", "service": settings.PROJECT_NAME}
