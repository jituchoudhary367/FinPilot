"""Authentication and session management endpoints."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, get_auth_context, require_csrf, validate_csrf_headers
from app.core.config import Settings
from app.core.errors import AppException
from app.core.rate_limit import enforce_auth_rate_limit, get_client_ip
from app.core.security import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
)
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.auth import (
    AuthSessionResponse,
    ChangePasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    UserResponse,
)
from app.services.audit import record_standalone_audit_event
from app.services.auth import (
    IssuedAuthTokens,
    change_user_password,
    login_user,
    logout_user_session,
    refresh_session,
    register_user,
)

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        status=user.status,
        email_verified=user.email_verified,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


def _set_auth_cookies(
    response: Response,
    *,
    settings: Settings,
    tokens: IssuedAuthTokens,
) -> None:
    access_max_age = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    refresh_max_age = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60

    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=tokens.access_token,
        max_age=access_max_age,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=tokens.refresh_token,
        max_age=refresh_max_age,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path=f"{settings.API_V1_PREFIX}/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=tokens.csrf_token,
        max_age=refresh_max_age,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )


def _clear_auth_cookies(response: Response, *, settings: Settings) -> None:
    response.delete_cookie(
        key=ACCESS_COOKIE_NAME,
        path="/",
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=f"{settings.API_V1_PREFIX}/auth",
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path="/",
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )


def _build_auth_response(tokens: IssuedAuthTokens) -> AuthSessionResponse:
    return AuthSessionResponse(
        user=_to_user_response(tokens.user),
        session_id=tokens.session.id,
        expires_at=tokens.session.expires_at,
        csrf_token=tokens.csrf_token,
    )


@auth_router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> AuthSessionResponse:
    """Create a user account and start an authenticated cookie session."""
    await enforce_auth_rate_limit(request, "register")
    settings: Settings = request.app.state.settings
    tokens = await register_user(
        db,
        session_factory=request.app.state.db_session_factory,
        settings=settings,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
        request_id=getattr(request.state, "request_id", None),
        user_agent=request.headers.get("User-Agent"),
        ip_address=get_client_ip(request),
    )
    _set_auth_cookies(response, settings=settings, tokens=tokens)
    return _build_auth_response(tokens)


@auth_router.post(
    "/login",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and start session",
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> AuthSessionResponse:
    """Verify credentials and issue HttpOnly session cookies + CSRF token."""
    await enforce_auth_rate_limit(request, "login")
    settings: Settings = request.app.state.settings
    tokens = await login_user(
        db,
        session_factory=request.app.state.db_session_factory,
        settings=settings,
        email=payload.email,
        password=payload.password,
        request_id=getattr(request.state, "request_id", None),
        user_agent=request.headers.get("User-Agent"),
        ip_address=get_client_ip(request),
    )
    _set_auth_cookies(response, settings=settings, tokens=tokens)
    return _build_auth_response(tokens)


@auth_router.post(
    "/refresh",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Rotate refresh token and renew access session",
)
async def refresh(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> AuthSessionResponse:
    """Validate refresh cookie + CSRF token and issue rotated session credentials."""
    await enforce_auth_rate_limit(request, "refresh")
    settings: Settings = request.app.state.settings
    request_id = getattr(request.state, "request_id", None)

    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    if not raw_refresh:
        raise AppException(
            "Refresh session cookie is missing",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="missing_refresh_token",
        )

    if not validate_csrf_headers(request):
        await record_standalone_audit_event(
            request.app.state.db_session_factory,
            action="auth.csrf.failed",
            outcome="denied",
            request_id=request_id,
            metadata={"path": request.url.path, "method": request.method},
        )
        raise AppException(
            "CSRF validation failed",
            status_code=status.HTTP_403_FORBIDDEN,
            code="csrf_validation_failed",
        )

    tokens = await refresh_session(
        db,
        session_factory=request.app.state.db_session_factory,
        settings=settings,
        raw_refresh_token=raw_refresh,
        request_id=request_id,
    )
    _set_auth_cookies(response, settings=settings, tokens=tokens)
    return _build_auth_response(tokens)


@auth_router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke current session and clear cookies",
)
async def logout(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Revoke the caller's session and clear authentication cookies."""
    settings: Settings = request.app.state.settings
    await logout_user_session(
        db,
        user=auth.user,
        user_session=auth.session,
        request_id=getattr(request.state, "request_id", None),
    )
    _clear_auth_cookies(response, settings=settings)
    return MessageResponse(message="Logged out successfully")


@auth_router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve current authenticated user",
)
async def get_me(auth: AuthContext = Depends(get_auth_context)) -> UserResponse:
    """Return the current authenticated user's safe profile."""
    return _to_user_response(auth.user)


@auth_router.post(
    "/change-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Change password and revoke all active sessions",
)
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Change the user's password and revoke all active sessions across devices."""
    await enforce_auth_rate_limit(request, "change_password")
    settings: Settings = request.app.state.settings
    await change_user_password(
        db,
        session_factory=request.app.state.db_session_factory,
        user=auth.user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        request_id=getattr(request.state, "request_id", None),
    )
    _clear_auth_cookies(response, settings=settings)
    return MessageResponse(message="Password updated and active sessions revoked")
