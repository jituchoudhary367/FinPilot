"""FastAPI application factory and lifecycle management."""

import asyncio
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.agents.registry import build_default_agent_registry
from app.api.v1.health import root_health_router
from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.db.redis import check_redis_health, close_redis_client, create_redis_client
from app.db.session import check_database_health, create_db_engine, create_session_factory
from app.llm.providers import build_llm_provider
from app.mcp.connection_manager import MCPConnectionManager
from app.mcp.telemetry import MCPTelemetryRegistry

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FinPilot FastAPI application."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.LOG_LEVEL)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.settings = resolved_settings
        db_engine = create_db_engine(resolved_settings)
        db_session_factory = create_session_factory(db_engine)
        redis_client = create_redis_client(resolved_settings)
        mcp_connection_manager = MCPConnectionManager(resolved_settings)
        mcp_telemetry = MCPTelemetryRegistry()
        agent_registry = build_default_agent_registry()
        llm_provider = build_llm_provider(resolved_settings)

        application.state.db_engine = db_engine
        application.state.db_session_factory = db_session_factory
        application.state.redis_client = redis_client
        application.state.mcp_connection_manager = mcp_connection_manager
        application.state.mcp_telemetry = mcp_telemetry
        application.state.agent_registry = agent_registry
        application.state.llm_provider = llm_provider

        logger.info(
            "Starting application",
            extra={
                "app_name": resolved_settings.APP_NAME,
                "environment": resolved_settings.APP_ENV,
                "version": resolved_settings.APP_VERSION,
            },
        )

        db_health, redis_health = await asyncio.gather(
            check_database_health(
                db_engine, timeout_seconds=resolved_settings.DATABASE_CONNECT_TIMEOUT
            ),
            check_redis_health(
                redis_client, timeout_seconds=resolved_settings.REDIS_SOCKET_TIMEOUT
            ),
        )
        if db_health.status != "up" or redis_health.status != "up":
            logger.warning(
                "One or more dependencies are unavailable at startup",
                extra={
                    "database_status": db_health.status,
                    "redis_status": redis_health.status,
                },
            )

        try:
            yield
        finally:
            logger.info("Shutting down application resources")
            await mcp_connection_manager.shutdown_all()
            await close_redis_client(redis_client)
            await db_engine.dispose()

    application = FastAPI(
        title=resolved_settings.APP_NAME,
        version=resolved_settings.APP_VERSION,
        debug=resolved_settings.DEBUG,
        lifespan=lifespan,
        docs_url="/docs" if resolved_settings.APP_ENV != "production" else None,
        redoc_url="/redoc" if resolved_settings.APP_ENV != "production" else None,
        openapi_url="/openapi.json" if resolved_settings.APP_ENV != "production" else None,
    )
    application.state.settings = resolved_settings

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def request_context_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        request.state.request_id = request_id
        start = time.perf_counter()

        response = await call_next(request)

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "Request completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response

    register_exception_handlers(application)
    application.include_router(root_health_router)
    application.include_router(api_v1_router, prefix=resolved_settings.API_V1_PREFIX)

    return application


app = create_app()
