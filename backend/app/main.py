"""FastAPI application factory and hardened production lifecycle management."""

import asyncio
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.agents.registry import build_default_agent_registry
from app.api.v1.health import root_health_router
from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.errors import AppException, _build_error_response, register_exception_handlers
from app.core.logging import configure_logging
from app.core.rate_limit import enforce_api_rate_limit
from app.core.security_middleware import RequestBodyLimitMiddleware, SecurityHeadersMiddleware
from app.db.redis import check_redis_health, close_redis_client, create_redis_client
from app.db.session import check_database_health, create_db_engine, create_session_factory
from app.llm.providers import build_llm_provider
from app.mcp.connection_manager import MCPConnectionManager
from app.mcp.telemetry import MCPTelemetryRegistry
from app.observability.context import (
    bind_observability_context,
    format_traceparent,
    resolve_or_create_trace_id,
)
from app.observability.metrics import (
    HTTP_REQUEST_DURATION_SECONDS,
    HTTP_REQUESTS_TOTAL,
    RATE_LIMIT_REJECTIONS_TOTAL,
)

logger = logging.getLogger(__name__)


def _route_path_label(request: Request) -> str:
    """Return low-cardinality route template path when resolved, avoiding raw UUID explosion."""
    route = request.scope.get("route")
    path_template = getattr(route, "path", None)
    if isinstance(path_template, str) and path_template:
        return path_template
    return "unmatched"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FinPilot FastAPI application."""
    resolved_settings = settings or get_settings()
    configure_logging(
        resolved_settings.LOG_LEVEL,
        service=resolved_settings.APP_NAME.lower(),
        environment=resolved_settings.APP_ENV,
        redact=resolved_settings.LOG_REDACTION_ENABLED,
    )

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

    if "*" not in resolved_settings.TRUSTED_HOSTS and resolved_settings.TRUSTED_HOSTS:
        application.add_middleware(
            TrustedHostMiddleware, allowed_hosts=resolved_settings.TRUSTED_HOSTS
        )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=resolved_settings.CORS_ALLOW_METHODS,
        allow_headers=resolved_settings.CORS_ALLOW_HEADERS,
    )
    application.add_middleware(
        RequestBodyLimitMiddleware, max_body_bytes=resolved_settings.REQUEST_MAX_BODY_BYTES
    )
    application.add_middleware(SecurityHeadersMiddleware, settings=resolved_settings)

    @application.middleware("http")
    async def request_context_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        trace_id = resolve_or_create_trace_id(
            traceparent_header=request.headers.get("traceparent"),
            trace_id_header=request.headers.get("X-Trace-ID"),
        )
        workspace_hdr = request.headers.get("X-Workspace-ID")
        request.state.request_id = request_id
        request.state.trace_id = trace_id
        start = time.perf_counter()

        with bind_observability_context(
            trace_id=trace_id,
            request_id=request_id,
            workspace_id=workspace_hdr,
        ):
            rate_info: tuple[int, int, int] | None = None
            try:
                rate_info = await enforce_api_rate_limit(request)
                response = await call_next(request)
            except AppException as exc:
                if exc.status_code == 429:
                    RATE_LIMIT_REJECTIONS_TOTAL.labels(scope=exc.code).inc()
                    err_resp = _build_error_response(
                        status_code=429,
                        code=exc.code,
                        message=exc.message,
                        request=request,
                    )
                    err_resp.headers["Retry-After"] = "60"
                    err_resp.headers["X-Request-ID"] = request_id
                    err_resp.headers["X-Trace-ID"] = trace_id
                    return err_resp
                raise

            duration_secs = time.perf_counter() - start
            duration_ms = round(duration_secs * 1000, 2)
            path_label = _route_path_label(request)
            if resolved_settings.METRICS_ENABLED and path_label != "/metrics":
                HTTP_REQUESTS_TOTAL.labels(
                    method=request.method,
                    path=path_label,
                    status_code=str(response.status_code),
                ).inc()
                HTTP_REQUEST_DURATION_SECONDS.labels(
                    method=request.method,
                    path=path_label,
                ).observe(duration_secs)

            response.headers["X-Request-ID"] = request_id
            response.headers["X-Trace-ID"] = trace_id
            response.headers["traceparent"] = format_traceparent(trace_id)
            if rate_info is not None:
                limit_val, remaining_val, reset_val = rate_info
                response.headers["X-RateLimit-Limit"] = str(limit_val)
                response.headers["X-RateLimit-Remaining"] = str(remaining_val)
                response.headers["X-RateLimit-Reset"] = str(reset_val)

            logger.info(
                "Request completed",
                extra={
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
