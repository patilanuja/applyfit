from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from app.config import Settings, get_settings
from app.db import create_engine, create_sessionmaker
from app.errors import ERROR_RESPONSES, add_error_handlers
from app.llm import create_provider
from app.routers import applications, auth, health, me, resumes


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(settings.database_url)
        app.state.sessionmaker = create_sessionmaker(engine)
        app.state.redis = Redis.from_url(
            settings.redis_url, socket_connect_timeout=2, socket_timeout=2
        )
        app.state.llm = create_provider(settings)
        yield
        await app.state.llm.aclose()
        await app.state.redis.aclose()
        await engine.dispose()

    app = FastAPI(title="ApplyFit API", version="0.1.0", lifespan=lifespan)
    # Added before CORS, so CORS wraps it and its errors carry CORS headers too.
    app.middleware("http")(resumes.limit_upload_size)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins.split(","),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.settings = settings
    add_error_handlers(app)
    # Health stays at the root for Render's health check; everything else is versioned.
    app.include_router(health.router)
    api_v1 = APIRouter(prefix="/api/v1", responses=ERROR_RESPONSES)
    api_v1.include_router(auth.router)
    api_v1.include_router(me.router)
    api_v1.include_router(applications.router)
    api_v1.include_router(resumes.router)
    app.include_router(api_v1)
    return app


app = create_app()
