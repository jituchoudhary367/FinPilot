"""Official MCP SDK connection manager supporting stdio and Streamable HTTP transports."""

import asyncio
import contextlib
import ipaddress
import json
import logging
import os
import sys
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from uuid import UUID

import httpx
from fastapi import status
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import CallToolResult, Tool

from app.core.config import Settings
from app.core.credentials import decrypt_secret, scrub_secrets
from app.core.errors import AppException
from app.core.mcp_types import MCPTransportType
from app.mcp.adapters import get_provider_adapter
from app.mcp.reliability import MCPTimeoutExecutionError, MCPTransientExecutionError
from app.models.mcp_credential import MCPCredential
from app.models.mcp_server import MCPServer
from mcp import ClientSession

logger = logging.getLogger(__name__)

_BACKEND_ROOT = str(Path(__file__).resolve().parents[2])

_FORBIDDEN_STDIO_EXECUTABLES = frozenset(
    {
        "sh",
        "bash",
        "zsh",
        "fish",
        "dash",
        "cmd",
        "cmd.exe",
        "powershell",
        "powershell.exe",
        "pwsh",
        "pwsh.exe",
        "curl",
        "wget",
        "nc",
        "ncat",
    }
)
_FORBIDDEN_ARG_FLAGS = frozenset({"-c", "-e", "--eval", "exec", "eval"})
_SHELL_METACHARACTERS = (";", "&&", "||", "|", ">", "<", "`", "$(", "\n", "\r")
_SAFE_CHILD_ENV_KEYS = (
    "PATH",
    "SYSTEMROOT",
    "COMSPEC",
    "WINDIR",
    "TMP",
    "TEMP",
    "LANG",
    "LC_ALL",
    "VIRTUAL_ENV",
)


class MCPToolCallError(Exception):
    """Non-transient remote MCP tool invocation failure."""


def _is_forbidden_ip_address(hostname: str) -> bool:
    """Return True if hostname is a literal private/loopback/link-local/reserved IP."""
    try:
        ip = ipaddress.ip_address(hostname)
    except ValueError:
        return False
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_server_connection_config(
    *,
    transport_type: str,
    connection_config: dict[str, Any],
    settings: Settings,
) -> None:
    """Strictly validate stdio or streamable_http server configurations against SSRF/RCE."""
    if not isinstance(connection_config, dict):
        raise AppException(
            "connection_config must be a JSON object",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="invalid_connection_config",
        )

    if transport_type == MCPTransportType.STDIO.value:
        raw_cmd = connection_config.get("command")
        if not isinstance(raw_cmd, str) or not raw_cmd.strip():
            raise AppException(
                "stdio transport requires a non-empty 'command'",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_stdio_command",
            )
        cmd_clean = raw_cmd.strip()
        if any(ch in cmd_clean for ch in _SHELL_METACHARACTERS):
            raise AppException(
                "Forbidden characters detected in stdio command",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="unsafe_stdio_command",
            )

        exe_name = Path(cmd_clean).name.lower()
        exe_stem = exe_name[:-4] if exe_name.endswith(".exe") else exe_name
        allowed_exes = {item.lower() for item in settings.MCP_ALLOWED_STDIO_EXECUTABLES}

        if exe_name in _FORBIDDEN_STDIO_EXECUTABLES or exe_stem in _FORBIDDEN_STDIO_EXECUTABLES:
            raise AppException(
                f"Shell or unsafe binary '{cmd_clean}' is forbidden for stdio MCP servers",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="forbidden_stdio_executable",
            )

        # Allow relative bare names (e.g. 'python') or current sys.executable
        if ("/" in cmd_clean or "\\" in cmd_clean) and Path(cmd_clean).resolve() != Path(
            sys.executable
        ).resolve():
            raise AppException(
                "Arbitrary filesystem executable paths are not permitted for stdio MCP servers",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="unapproved_stdio_executable_path",
            )
        if exe_stem not in allowed_exes and exe_name not in allowed_exes:
            raise AppException(
                f"Executable '{cmd_clean}' is not in MCP_ALLOWED_STDIO_EXECUTABLES",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="unapproved_stdio_executable",
            )

        raw_args = connection_config.get("args")
        if (
            not isinstance(raw_args, list)
            or not raw_args
            or not all(isinstance(item, str) for item in raw_args)
        ):
            raise AppException(
                "stdio transport requires a non-empty list of string 'args'",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_stdio_args",
            )
        for arg in raw_args:
            stripped = arg.strip()
            if stripped in _FORBIDDEN_ARG_FLAGS or any(ch in arg for ch in _SHELL_METACHARACTERS):
                raise AppException(
                    "Forbidden flag or shell metacharacter in stdio args",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="unsafe_stdio_args",
                )

        allowed_prefixes = tuple(settings.MCP_ALLOWED_STDIO_SCRIPT_PREFIXES)
        if len(raw_args) >= 2 and raw_args[0] == "-m":
            module_name = raw_args[1].strip()
            if not allowed_prefixes or not module_name.startswith(allowed_prefixes):
                raise AppException(
                    f"stdio module '{module_name}' is outside MCP_ALLOWED_STDIO_SCRIPT_PREFIXES",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="unapproved_stdio_module",
                )
        else:
            first_arg = raw_args[0].strip()
            if not allowed_prefixes or not first_arg.startswith(allowed_prefixes):
                raise AppException(
                    "stdio command arguments must invoke an allowlisted '-m <module>' adapter",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="unapproved_stdio_module",
                )
        return

    if transport_type == MCPTransportType.STREAMABLE_HTTP.value:
        raw_url = connection_config.get("url")
        if not isinstance(raw_url, str) or not raw_url.strip():
            raise AppException(
                "streamable_http transport requires a non-empty 'url'",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_http_url",
            )
        parsed = urlparse(raw_url.strip())
        if not parsed.scheme or not parsed.hostname:
            raise AppException(
                "streamable_http URL must include scheme and hostname",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_http_url",
            )

        hostname = parsed.hostname.lower()
        allowed_hosts = {h.lower() for h in settings.MCP_ALLOWED_REMOTE_HOSTS}
        if hostname not in allowed_hosts:
            raise AppException(
                f"Remote MCP host '{hostname}' is not in MCP_ALLOWED_REMOTE_HOSTS",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="disallowed_remote_host",
            )

        # Even if misconfigured, always reject link-local cloud metadata IPs like 169.254.169.254
        if _is_forbidden_ip_address(hostname) and hostname not in {"127.0.0.1", "localhost"}:
            raise AppException(
                f"Remote MCP IP '{hostname}' is blocked by SSRF protection",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="ssrf_blocked_ip",
            )

        if parsed.scheme == "https":
            return
        if parsed.scheme == "http" and hostname in {"127.0.0.1", "localhost"}:
            return
        raise AppException(
            "streamable_http URLs must use HTTPS (HTTP allowed only for allowlisted localhost)",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="insecure_remote_scheme",
        )

    raise AppException(
        f"Unsupported MCP transport_type: '{transport_type}'",
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        code="unsupported_transport",
    )


def _resolve_stdio_executable(command: str) -> str:
    """Resolve approved python aliases to the active interpreter."""
    cleaned = command.strip()
    stem = Path(cleaned).name.lower()
    if stem in {"python", "python.exe", "python3", "python3.exe"}:
        return sys.executable
    return cleaned


def _build_safe_child_env(
    server_env: dict[str, Any] | None,
    decrypted_env_secrets: dict[str, str],
) -> dict[str, str]:
    """Construct a minimal least-privilege environment without parent application secrets."""
    env: dict[str, str] = {}
    for key in _SAFE_CHILD_ENV_KEYS:
        val = os.environ.get(key)
        if val:
            env[key] = val

    existing_pythonpath = os.environ.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{_BACKEND_ROOT}{os.pathsep}{existing_pythonpath}"
        if existing_pythonpath
        else _BACKEND_ROOT
    )
    if isinstance(server_env, dict):
        for k, v in server_env.items():
            if isinstance(k, str) and isinstance(v, (str, int, float, bool)):
                env[k] = str(v)
    env.update(decrypted_env_secrets)
    return env


def _extract_call_result_payload(result: CallToolResult) -> Any:
    """Extract normalized JSON or structured data from an MCP CallToolResult."""
    if result.structuredContent is not None:
        return result.structuredContent

    text_chunks: list[str] = []
    other_items: list[dict[str, Any]] = []
    for block in result.content:
        block_type = getattr(block, "type", None)
        if block_type == "text":
            text_chunks.append(getattr(block, "text", ""))
        elif hasattr(block, "model_dump"):
            other_items.append(block.model_dump(mode="json"))

    if len(text_chunks) == 1 and not other_items:
        raw_text = text_chunks[0].strip()
        try:
            return json.loads(raw_text)
        except json.JSONDecodeError:
            return {"text": raw_text}

    if text_chunks and not other_items:
        parsed_blocks: list[Any] = []
        for chunk in text_chunks:
            try:
                parsed_blocks.append(json.loads(chunk))
            except json.JSONDecodeError:
                parsed_blocks.append(chunk)
        return parsed_blocks if len(parsed_blocks) > 1 else parsed_blocks[0]

    return {
        "text": text_chunks,
        "content": other_items,
    }


@dataclass
class _SessionCommand:
    op: str
    payload: Any
    future: asyncio.Future[Any]


class _ManagedMCPSession:
    """Dedicated-task MCP ClientSession owner so cancel scopes enter and exit in one task."""

    def __init__(
        self,
        *,
        server: MCPServer,
        settings: Settings,
        decrypted_headers: dict[str, str],
        decrypted_env: dict[str, str],
        decrypted_query: dict[str, str],
        secret_values: list[str],
        credential_fingerprint: str,
    ) -> None:
        self.server_id = server.id
        self.workspace_id = server.workspace_id
        self.server_name = server.name
        self.provider_code = server.provider_code
        self.transport_type = server.transport_type
        self.connection_config = dict(server.connection_config or {})
        self.settings = settings
        self.decrypted_headers = decrypted_headers
        self.decrypted_env = decrypted_env
        self.decrypted_query = decrypted_query
        self.secret_values = secret_values
        self.credential_fingerprint = credential_fingerprint

        self._queue: asyncio.Queue[_SessionCommand] = asyncio.Queue()
        self._ready_future: asyncio.Future[None] | None = None
        self._owner_task: asyncio.Task[None] | None = None
        self.is_alive = False

    async def start(self) -> None:
        loop = asyncio.get_running_loop()
        self._ready_future = loop.create_future()
        self._owner_task = asyncio.create_task(self._run(), name=f"mcp-session-{self.server_id}")
        await asyncio.wait_for(
            self._ready_future, timeout=self.settings.MCP_CONNECT_TIMEOUT_SECONDS
        )

    async def _run(self) -> None:
        ready = self._ready_future
        if ready is None:
            raise RuntimeError("Session ready future was not initialized")
        stack = contextlib.AsyncExitStack()
        try:
            read_stream: Any
            write_stream: Any
            if self.transport_type == MCPTransportType.STDIO.value:
                command = _resolve_stdio_executable(str(self.connection_config["command"]))
                args = [str(a) for a in self.connection_config["args"]]
                cwd = self.connection_config.get("cwd")
                env = _build_safe_child_env(
                    self.connection_config.get("env"),
                    self.decrypted_env,
                )
                params = StdioServerParameters(
                    command=command,
                    args=args,
                    env=env,
                    cwd=str(cwd) if cwd else None,
                )
                read_stream, write_stream = await stack.enter_async_context(stdio_client(params))
            else:
                adapter = get_provider_adapter(self.provider_code)
                base_url = str(self.connection_config["url"])
                if self.decrypted_query:
                    parsed = urlparse(base_url)
                    qs = dict(parse_qsl(parsed.query))
                    qs.update(self.decrypted_query)
                    base_url = urlunparse(parsed._replace(query=urlencode(qs)))
                headers = {
                    **adapter.default_headers,
                    **{
                        str(k): str(v)
                        for k, v in (self.connection_config.get("headers") or {}).items()
                    },
                    **self.decrypted_headers,
                }
                http_client = await stack.enter_async_context(
                    httpx.AsyncClient(
                        headers=headers,
                        timeout=httpx.Timeout(
                            connect=self.settings.MCP_CONNECT_TIMEOUT_SECONDS,
                            read=self.settings.MCP_EXECUTE_TIMEOUT_SECONDS,
                            write=self.settings.MCP_CONNECT_TIMEOUT_SECONDS,
                            pool=self.settings.MCP_CONNECT_TIMEOUT_SECONDS,
                        ),
                        follow_redirects=False,
                    )
                )
                read_stream, write_stream, _ = await stack.enter_async_context(
                    streamable_http_client(base_url, http_client=http_client)
                )

            session = await stack.enter_async_context(ClientSession(read_stream, write_stream))
            await session.initialize()
            self.is_alive = True
            if not ready.done():
                ready.set_result(None)

            while True:
                cmd = await self._queue.get()
                if cmd.op == "close":
                    if not cmd.future.done():
                        cmd.future.set_result(None)
                    break
                try:
                    if cmd.op == "list_tools":
                        tools: list[Tool] = []
                        cursor: str | None = None
                        while True:
                            res = await session.list_tools(cursor=cursor)
                            tools.extend(res.tools)
                            if not res.nextCursor:
                                break
                            cursor = res.nextCursor
                        if not cmd.future.done():
                            cmd.future.set_result(tools)
                    elif cmd.op == "call_tool":
                        tool_name, arguments, timeout_seconds = cmd.payload
                        call_res = await session.call_tool(
                            name=tool_name,
                            arguments=arguments,
                            read_timeout_seconds=timedelta(seconds=timeout_seconds),
                        )
                        if not cmd.future.done():
                            cmd.future.set_result(call_res)
                except Exception as exc:
                    if not cmd.future.done():
                        cmd.future.set_exception(exc)
                    if isinstance(exc, (EOFError, BrokenPipeError, ConnectionError, OSError)):
                        self.is_alive = False
                        break
        except Exception as exc:
            self.is_alive = False
            if not ready.done():
                ready.set_exception(exc)
            while not self._queue.empty():
                pending = self._queue.get_nowait()
                if not pending.future.done():
                    pending.future.set_exception(exc)
        finally:
            self.is_alive = False
            with contextlib.suppress(Exception):
                await stack.aclose()

    async def list_tools(self) -> list[Tool]:
        if not self.is_alive:
            raise MCPTransientExecutionError("MCP session is not connected")
        fut: asyncio.Future[list[Tool]] = asyncio.get_running_loop().create_future()
        await self._queue.put(_SessionCommand("list_tools", None, fut))
        try:
            return await asyncio.wait_for(fut, timeout=self.settings.MCP_CONNECT_TIMEOUT_SECONDS)
        except TimeoutError as exc:
            raise MCPTimeoutExecutionError("MCP tool discovery timed out") from exc
        except Exception as exc:
            safe_msg = scrub_secrets(str(exc), self.secret_values)
            if not self.is_alive:
                raise MCPTransientExecutionError(f"MCP session terminated: {safe_msg}") from exc
            raise MCPTransientExecutionError(f"MCP tool discovery failed: {safe_msg}") from exc

    async def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        *,
        timeout_seconds: float,
    ) -> Any:
        if not self.is_alive:
            raise MCPTransientExecutionError("MCP session is not connected")
        fut: asyncio.Future[CallToolResult] = asyncio.get_running_loop().create_future()
        await self._queue.put(
            _SessionCommand("call_tool", (tool_name, arguments, timeout_seconds), fut)
        )
        try:
            result = await asyncio.wait_for(fut, timeout=timeout_seconds + 0.5)
        except TimeoutError as exc:
            raise MCPTimeoutExecutionError(
                f"MCP tool '{tool_name}' exceeded {timeout_seconds}s timeout"
            ) from exc
        except httpx.HTTPError as exc:
            safe_msg = scrub_secrets(str(exc), self.secret_values)
            raise MCPTransientExecutionError(
                f"HTTP transport error invoking '{tool_name}': {safe_msg}"
            ) from exc
        except Exception as exc:
            safe_msg = scrub_secrets(str(exc), self.secret_values)
            if (
                isinstance(exc, (EOFError, BrokenPipeError, ConnectionError, OSError))
                or not self.is_alive
            ):
                raise MCPTransientExecutionError(
                    f"MCP transport terminated unexpectedly: {safe_msg}"
                ) from exc
            raise MCPTransientExecutionError(
                f"MCP protocol call failed for '{tool_name}': {safe_msg}"
            ) from exc

        if result.isError:
            payload = _extract_call_result_payload(result)
            raw_err = payload if isinstance(payload, str) else json.dumps(payload, default=str)
            safe_err = scrub_secrets(raw_err, self.secret_values)
            lowered = safe_err.lower()
            if any(
                hint in lowered
                for hint in (
                    "timeout",
                    "temporarily unavailable",
                    "rate limit",
                    "429",
                    "503",
                    "502",
                )
            ):
                raise MCPTransientExecutionError(f"Remote MCP tool transient error: {safe_err}")
            raise MCPToolCallError(f"Remote MCP tool returned error: {safe_err}")

        return _extract_call_result_payload(result)

    async def close(self) -> None:
        self.is_alive = False
        if self._owner_task is None:
            return
        if not self._owner_task.done():
            fut: asyncio.Future[None] = asyncio.get_running_loop().create_future()
            await self._queue.put(_SessionCommand("close", None, fut))
            with contextlib.suppress(Exception):
                await asyncio.wait_for(self._owner_task, timeout=3.0)
            if not self._owner_task.done():
                self._owner_task.cancel()
                with contextlib.suppress(BaseException):
                    await self._owner_task


class MCPConnectionManager:
    """Manages active MCP protocol sessions keyed by (workspace_id, server_id)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._sessions: dict[tuple[UUID, UUID], _ManagedMCPSession] = {}
        self._locks: dict[tuple[UUID, UUID], asyncio.Lock] = {}

    def _get_lock(self, key: tuple[UUID, UUID]) -> asyncio.Lock:
        lock = self._locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[key] = lock
        return lock

    def is_connected(self, workspace_id: UUID, server_id: UUID) -> bool:
        session = self._sessions.get((workspace_id, server_id))
        return bool(session and session.is_alive)

    def _build_credentials(
        self, credentials: list[MCPCredential]
    ) -> tuple[dict[str, str], dict[str, str], dict[str, str], list[str], str]:
        headers: dict[str, str] = {}
        env: dict[str, str] = {}
        query: dict[str, str] = {}
        secrets: list[str] = []
        fp_parts: list[str] = []

        for cred in credentials:
            if not cred.is_active:
                continue
            secret = decrypt_secret(cred.encrypted_secret, self._settings)
            secrets.append(secret)
            fp_parts.append(f"{cred.id}:{cred.key_version}:{cred.is_active}")
            if cred.injection_target == "header":
                headers[cred.target_key] = secret
            elif cred.injection_target == "env":
                env[cred.target_key] = secret
            elif cred.injection_target == "query":
                query[cred.target_key] = secret
        return headers, env, query, secrets, "|".join(fp_parts)

    async def ensure_connected(
        self,
        server: MCPServer,
        credentials: list[MCPCredential],
    ) -> _ManagedMCPSession:
        """Return an active initialized ClientSession, connecting or reconnecting as needed."""
        validate_server_connection_config(
            transport_type=server.transport_type,
            connection_config=server.connection_config,
            settings=self._settings,
        )
        key = (server.workspace_id, server.id)
        lock = self._get_lock(key)
        headers, env, query, secrets, cred_fp = self._build_credentials(credentials)

        async with lock:
            existing = self._sessions.get(key)
            if existing is not None:
                if existing.is_alive and existing.credential_fingerprint == cred_fp:
                    return existing
                await existing.close()
                self._sessions.pop(key, None)

            managed = _ManagedMCPSession(
                server=server,
                settings=self._settings,
                decrypted_headers=headers,
                decrypted_env=env,
                decrypted_query=query,
                secret_values=secrets,
                credential_fingerprint=cred_fp,
            )
            try:
                await managed.start()
            except TimeoutError as exc:
                await managed.close()
                raise MCPTimeoutExecutionError(
                    f"Timed out connecting to MCP server '{server.name}'"
                ) from exc
            except Exception as exc:
                await managed.close()
                safe_msg = scrub_secrets(str(exc), secrets)
                raise MCPTransientExecutionError(
                    f"Failed to connect to MCP server '{server.name}': {safe_msg}"
                ) from exc

            self._sessions[key] = managed
            return managed

    async def discover_tools(
        self,
        server: MCPServer,
        credentials: list[MCPCredential],
    ) -> list[Tool]:
        """Connect to the MCP server over protocol and fetch its declared tool list."""
        session = await self.ensure_connected(server, credentials)
        try:
            return await session.list_tools()
        except Exception:
            if not session.is_alive:
                self._sessions.pop((server.workspace_id, server.id), None)
            raise

    async def call_tool(
        self,
        server: MCPServer,
        credentials: list[MCPCredential],
        *,
        tool_name: str,
        arguments: dict[str, Any],
        timeout_seconds: float,
    ) -> Any:
        """Invoke a tool on the active MCP session, cleaning dead handles on transport drop."""
        session = await self.ensure_connected(server, credentials)
        try:
            return await session.call_tool(
                tool_name=tool_name,
                arguments=arguments,
                timeout_seconds=timeout_seconds,
            )
        except Exception:
            if not session.is_alive:
                self._sessions.pop((server.workspace_id, server.id), None)
            raise

    async def disconnect(self, workspace_id: UUID, server_id: UUID) -> bool:
        """Close an active MCP session cleanly if connected."""
        key = (workspace_id, server_id)
        lock = self._get_lock(key)
        async with lock:
            session = self._sessions.pop(key, None)
            if session is None:
                return False
            await session.close()
            return True

    async def shutdown_all(self) -> None:
        """Close every active MCP connection cleanly on application shutdown."""
        keys = list(self._sessions.keys())
        for workspace_id, server_id in keys:
            with contextlib.suppress(Exception):
                await self.disconnect(workspace_id, server_id)
