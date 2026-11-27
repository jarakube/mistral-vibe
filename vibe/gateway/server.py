from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
import hmac
import json
from urllib.parse import urlsplit

import httpx2
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

from vibe.core.config.vibe_schema import VibeConfigSchema
from vibe.observability.logging import logger
from vibe.utils.http import VibeAsyncHTTPClient, build_ssl_context, get_user_agent

_MAX_REQUEST_BYTES = 25 * 1024 * 1024
_DEFAULT_API_BASE = "https://api.mistral.ai/v1"


@dataclass(frozen=True)
class GatewaySettings:
    api_key: str
    api_base: str = _DEFAULT_API_BASE
    timeout_s: float = 720.0

    @classmethod
    def from_config(cls, config: VibeConfigSchema) -> GatewaySettings:
        provider = config.get_mistral_provider()
        if provider is None:
            raise ValueError("No Mistral provider is configured in Vibe")
        api_key = config.resolve_mistral_api_key()
        if not api_key:
            raise ValueError("Configure a Mistral API key in Vibe")
        api_base = provider.api_base.strip()
        _api_url(api_base, "chat/completions")
        return cls(api_key=api_key, api_base=api_base, timeout_s=config.api_timeout)


def create_app(settings: GatewaySettings) -> Starlette:
    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        app.state.settings = settings
        app.state.client = VibeAsyncHTTPClient(
            verify=build_ssl_context(),
            timeout=httpx2.Timeout(settings.timeout_s),
            follow_redirects=False,
        )
        try:
            yield
        finally:
            await app.state.client.aclose()

    return Starlette(
        routes=[
            Route("/v1/chat/completions", chat_completions, methods=["POST"]),
            Route("/v1/models", models, methods=["GET"]),
        ],
        lifespan=lifespan,
    )


async def chat_completions(request: Request) -> Response:
    settings: GatewaySettings = request.app.state.settings
    if error := _authorization_error(request, settings):
        return error
    if _too_large(request):
        return _error("Request body exceeds the 25 MiB limit", 413, "request_too_large")
    body = await _read_request_body(request)
    if isinstance(body, Response):
        return body
    payload = _parse_chat_request(body)
    if isinstance(payload, Response):
        return payload

    streaming = payload.get("stream") is True
    upstream = await _send(request, settings, "chat/completions", body, streaming)
    return await _forward_response(upstream, streaming=streaming)


async def _read_request_body(request: Request) -> bytes | Response:
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > _MAX_REQUEST_BYTES:
            return _error(
                "Request body exceeds the 25 MiB limit", 413, "request_too_large"
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _parse_chat_request(body: bytes) -> dict[str, object] | Response:
    try:
        payload = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return _error("Request body must be valid JSON", 400, "invalid_request_error")
    if not isinstance(payload, dict):
        return _error(
            "Request body must be a JSON object", 400, "invalid_request_error"
        )
    if not isinstance(payload.get("model"), str) or not payload["model"]:
        return _error("A model must be specified", 400, "invalid_request_error")
    return payload


async def models(request: Request) -> Response:
    settings: GatewaySettings = request.app.state.settings
    if error := _authorization_error(request, settings):
        return error
    upstream = await _send(request, settings, "models", None, streaming=False)
    return await _forward_response(upstream, streaming=False)


async def _send(
    request: Request,
    settings: GatewaySettings,
    endpoint: str,
    body: bytes | None,
    streaming: bool,
) -> httpx2.Response:
    headers = {
        "Authorization": f"Bearer {settings.api_key}",
        "User-Agent": get_user_agent("mistral"),
        "Accept": "text/event-stream" if streaming else "application/json",
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    client: VibeAsyncHTTPClient = request.app.state.client
    try:
        upstream_request = client.build_request(
            "POST" if body is not None else "GET",
            _api_url(settings.api_base, endpoint),
            content=body,
            headers=headers,
        )
        response = await client.send(upstream_request, stream=True)
    except httpx2.TimeoutException:
        return _synthetic_response(
            {
                "error": {
                    "message": "Mistral API request timed out",
                    "type": "server_error",
                }
            },
            504,
        )
    except httpx2.RequestError as exc:
        logger.warning("Mistral gateway request failed: %s", type(exc).__name__)
        return _synthetic_response(
            {
                "error": {
                    "message": "Could not reach Mistral API",
                    "type": "server_error",
                }
            },
            502,
        )

    correlation_id = response.headers.get("mistral-correlation-id")
    logger.info(
        "Mistral gateway response status=%s endpoint=%s correlation_id=%s",
        response.status_code,
        endpoint,
        correlation_id,
    )
    return response


async def _forward_response(response: httpx2.Response, *, streaming: bool) -> Response:
    headers = _response_headers(response)
    if streaming and response.is_success:

        async def stream_body() -> AsyncIterator[bytes]:
            try:
                async for chunk in response.aiter_bytes():
                    yield chunk
            finally:
                await response.aclose()

        headers.setdefault("Cache-Control", "no-cache")
        return StreamingResponse(
            stream_body(), status_code=response.status_code, headers=headers
        )

    try:
        content = await response.aread()
        return Response(content, status_code=response.status_code, headers=headers)
    finally:
        await response.aclose()


def _response_headers(response: httpx2.Response) -> dict[str, str]:
    headers = {}
    for name in ("content-type", "retry-after", "x-request-id"):
        if value := response.headers.get(name):
            headers[name] = value
    if correlation_id := response.headers.get("mistral-correlation-id"):
        headers["mistral-correlation-id"] = correlation_id
    return headers


def _authorization_error(
    request: Request, settings: GatewaySettings
) -> JSONResponse | None:
    if _authorized(request, settings):
        return None
    return _error("Invalid gateway API key", 401, "authentication_error")


def _authorized(request: Request, settings: GatewaySettings) -> bool:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    return scheme.lower() == "bearer" and hmac.compare_digest(
        token.strip(), settings.api_key
    )


def _too_large(request: Request) -> bool:
    length = request.headers.get("content-length")
    if length is None:
        return False
    try:
        return int(length) > _MAX_REQUEST_BYTES
    except ValueError:
        return True


def _api_url(api_base: str, endpoint: str) -> str:
    parsed = urlsplit(api_base)
    valid = all((
        parsed.scheme in {"http", "https"},
        bool(parsed.netloc),
        parsed.username is None,
        parsed.password is None,
        not parsed.query,
        not parsed.fragment,
    ))
    if not valid:
        raise ValueError(
            "MISTRAL_API_BASE must be an HTTP(S) base URL without credentials"
        )
    return f"{api_base.rstrip('/')}/{endpoint}"


def _error(message: str, status_code: int, error_type: str) -> JSONResponse:
    return JSONResponse(
        {
            "error": {
                "message": message,
                "type": error_type,
                "param": None,
                "code": None,
            }
        },
        status_code=status_code,
    )


def _synthetic_response(
    payload: dict[str, object], status_code: int
) -> httpx2.Response:
    return httpx2.Response(status_code, json=payload)
