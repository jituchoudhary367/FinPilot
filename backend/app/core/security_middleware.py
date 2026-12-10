"""Pure ASGI HTTP security headers and request body size protection middlewares."""

import json
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import Settings


class SecurityHeadersMiddleware:
    """Attach defensive HTTP response headers without breaking response streaming."""

    def __init__(self, app: ASGIApp, *, settings: Settings) -> None:
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self.settings.ENABLE_SECURITY_HEADERS:
            await self.app(scope, receive, send)
            return

        path: str = scope.get("path", "")
        use_hsts = self.settings.COOKIE_SECURE or self.settings.APP_ENV in (
            "staging",
            "production",
        )

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                raw_headers: list[tuple[bytes, bytes]] = list(message.get("headers", []))
                existing_names = {k.lower() for k, _ in raw_headers}

                def _add(name: bytes, val: bytes) -> None:
                    if name.lower() not in existing_names:
                        raw_headers.append((name, val))
                        existing_names.add(name.lower())

                _add(b"x-content-type-options", b"nosniff")
                _add(b"x-frame-options", b"DENY")
                _add(b"referrer-policy", b"strict-origin-when-cross-origin")
                _add(b"permissions-policy", b"camera=(), microphone=(), geolocation=()")
                _add(b"x-xss-protection", b"0")
                if use_hsts:
                    _add(b"strict-transport-security", b"max-age=31536000; includeSubDomains")
                if path.startswith("/api/"):
                    _add(b"cache-control", b"no-store")
                message = {**message, "headers": raw_headers}
            await send(message)

        await self.app(scope, receive, send_wrapper)


class _BodyTooLargeError(Exception):
    """Internal control-flow signal when streamed request payload exceeds configured cap."""


class RequestBodyLimitMiddleware:
    """Enforce bounded HTTP request payload sizes cleanly with HTTP 413 ErrorResponse JSON."""

    def __init__(self, app: ASGIApp, *, max_body_bytes: int) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers_dict: dict[bytes, bytes] = {k.lower(): v for k, v in (scope.get("headers") or [])}
        content_len_raw = headers_dict.get(b"content-length")
        request_id_raw = headers_dict.get(b"x-request-id")
        request_id = request_id_raw.decode("latin-1") if request_id_raw else None

        if content_len_raw is not None:
            try:
                content_len = int(content_len_raw.decode("latin-1"))
            except ValueError:
                await _send_413(send, max_bytes=self.max_body_bytes, request_id=request_id)
                return
            if content_len > self.max_body_bytes:
                await _send_413(send, max_bytes=self.max_body_bytes, request_id=request_id)
                return

        received_bytes = 0

        async def limited_receive() -> MutableMapping[str, Any]:
            nonlocal received_bytes
            chunk = await receive()
            if chunk["type"] == "http.request":
                body: bytes = chunk.get("body", b"")
                received_bytes += len(body)
                if received_bytes > self.max_body_bytes:
                    raise _BodyTooLargeError
            return chunk

        try:
            await self.app(scope, limited_receive, send)
        except _BodyTooLargeError:
            await _send_413(send, max_bytes=self.max_body_bytes, request_id=request_id)


async def _send_413(
    send: Callable[[MutableMapping[str, Any]], Awaitable[None]],
    *,
    max_bytes: int,
    request_id: str | None,
) -> None:
    payload = json.dumps(
        {
            "error": {
                "code": "payload_too_large",
                "message": f"Request payload exceeds maximum allowed size of {max_bytes} bytes.",
                "details": [],
            },
            "request_id": request_id,
        }
    ).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(payload)).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": payload})
