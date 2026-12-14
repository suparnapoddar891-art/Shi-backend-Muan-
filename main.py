"""SHI backend entry point.

Render start command:  uvicorn main:app --host 0.0.0.0 --port $PORT
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health, state
from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.errors import RequestContextMiddleware, install_error_handlers
from app.core.logging import configure_logging, get_logger
from app.database.session import create_tables, get_engine, init_engine
from app.services.cache import build_cache


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    settings = get_settings()
    init_engine(settings)
    if settings.auto_create_tables:
        create_tables()
    state.set_cache(build_cache(settings.redis_url))
    get_logger("shi").info("startup complete", extra={"environment": settings.environment})
    yield
    get_engine().dispose()          # graceful shutdown: release pooled connections
    get_logger("shi").info("shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="SHI", version="1.0.0", lifespan=lifespan,
                  docs_url=None if settings.environment == "production" else "/docs",
                  redoc_url=None, openapi_url=None if settings.environment == "production" else "/openapi.json")
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=False,
                       allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type", "X-Admin-Key", "X-Request-ID"])
    app.add_middleware(RequestContextMiddleware, max_bytes=settings.max_request_bytes)
    install_error_handlers(app)
    app.include_router(health.router)
    app.include_router(api_router)
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
