from starlette.responses import JSONResponse

from backend.app.core.deployment_config import load_settings


# Allow 50 MiB evidence plus multipart overhead.
MAX_REQUEST_BODY_BYTES = (
    16 * 1024
    if load_settings().cloud_demo
    else 51 * 1024 * 1024
)

ALLOWED_HOSTS = list(load_settings().allowed_hosts)

SECURITY_HEADERS = {
    b"x-content-type-options": b"nosniff",
    b"x-frame-options": b"DENY",
    b"referrer-policy": b"no-referrer",
    b"cache-control": b"no-store",
    b"permissions-policy": (
        b"camera=(), microphone=(), geolocation=()"
    ),
}


if load_settings().cloud_demo:
    SECURITY_HEADERS.update({b'content-security-policy': b"default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'; worker-src 'none'; manifest-src 'self'", b'strict-transport-security': b'max-age=31536000', b'cross-origin-opener-policy': b'same-origin', b'cross-origin-resource-policy': b'same-origin'})


class SecurityHeadersMiddleware:

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def protected_send(message):

            if message["type"] == "http.response.start":

                headers = [
                    (name, value)
                    for name, value in message.get(
                        "headers", []
                    )
                    if name.lower() not in SECURITY_HEADERS
                ]

                headers.extend(
                    SECURITY_HEADERS.items()
                )

                message = {
                    **message,
                    "headers": headers,
                }

            await send(message)

        await self.app(
            scope,
            receive,
            protected_send,
        )


class RequestSizeLimitMiddleware:

    def __init__(
        self,
        app,
        max_bytes=None,
    ):

        self.app = app

        self.max_bytes = (
            MAX_REQUEST_BODY_BYTES
            if max_bytes is None
            else max_bytes
        )

        if self.max_bytes <= 0:
            raise ValueError(
                "Request size limit must be positive"
            )

    async def __call__(self, scope, receive, send):

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def reject(status, detail):

            response = JSONResponse(
                status_code=status,
                content={"detail": detail},
            )

            await response(scope, receive, send)

        lengths = [
            value
            for name, value in scope.get("headers", [])
            if name.lower() == b"content-length"
        ]

        declared_length = None

        if len(lengths) > 1:

            await reject(
                400,
                "Invalid Content-Length",
            )

            return

        if lengths:

            try:

                raw = lengths[0]

                if not raw or not raw.isdigit():
                    raise ValueError

                declared_length = int(raw)

            except (ValueError, OverflowError):

                await reject(
                    400,
                    "Invalid Content-Length",
                )

                return

            if declared_length > self.max_bytes:

                await reject(
                    413,
                    "Request body exceeds maximum size",
                )

                return

        # Buffer only up to the configured limit before
        # passing the body to the application.
        chunks = []
        received = 0

        while True:

            message = await receive()

            if message["type"] == "http.disconnect":
                return

            if message["type"] != "http.request":

                await reject(
                    400,
                    "Invalid HTTP request body",
                )

                return

            chunk = message.get("body", b"")

            received += len(chunk)

            if received > self.max_bytes:

                await reject(
                    413,
                    "Request body exceeds maximum size",
                )

                return

            if chunk:
                chunks.append(chunk)

            if not message.get("more_body", False):
                break

        if (
            declared_length is not None
            and declared_length != received
        ):

            await reject(
                400,
                "Content-Length mismatch",
            )

            return

        index = 0

        async def replay_receive():

            nonlocal index

            if index < len(chunks):

                body = chunks[index]
                index += 1

                return {
                    "type": "http.request",
                    "body": body,
                    "more_body": index < len(chunks),
                }

            if not chunks and index == 0:

                index = 1

                return {
                    "type": "http.request",
                    "body": b"",
                    "more_body": False,
                }

            return await receive()

        await self.app(
            scope,
            replay_receive,
            send,
        )


# Cloud demo API policy.
# Authentication and RBAC remain enforced downstream.
import re


CLOUD_READ_PATHS = frozenset({
    "/api/health",
    "/api/auth/me",
    "/api/dashboard",
    "/api/cases",
    "/api/recovery/drills",
    "/api/recovery/statistics",
    "/api/reports/acceptance",
})

CLOUD_AUTH_WRITE_PATHS = frozenset({
    "/api/auth/login",
    "/api/auth/logout",
})

CLOUD_READ_PATTERNS = tuple(
    re.compile(pattern)
    for pattern in (
        r"/api/cases/CASE-[a-f0-9]{32}",
        r"/api/cases/CASE-[a-f0-9]{32}/evidence",
        r"/api/cases/CASE-[a-f0-9]{32}/timeline",
        r"/api/cases/CASE-[a-f0-9]{32}/correlations",
        r"/api/evidence/EVD-[a-f0-9]{32}",
        r"/api/evidence/EVD-[a-f0-9]{32}/custody",
        r"/api/evidence/EVD-[a-f0-9]{32}/custody/verify",
        r"/api/recovery/drills/DRILL-[0-9]{3}",
    )
)


def cloud_api_allowed(method, path):

    if method == "POST":
        return path in CLOUD_AUTH_WRITE_PATHS

    if method not in {"GET", "HEAD"}:
        return False

    if path in CLOUD_READ_PATHS:
        return True

    return any(
        pattern.fullmatch(path)
        for pattern in CLOUD_READ_PATTERNS
    )


class CloudReadOnlyMiddleware:

    def __init__(self, app):
        self.app = app
        self.enabled = load_settings().demo_read_only

    async def __call__(self, scope, receive, send):

        if (
            not self.enabled
            or scope["type"] != "http"
        ):
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        path = scope.get("path", "")

        if path == "/api" or path.startswith("/api/"):

            if not cloud_api_allowed(method, path):

                response = JSONResponse(
                    status_code=403,
                    content={
                        "detail":
                            "Operation unavailable in cloud demo."
                    },
                    headers={"Cache-Control": "no-store"},
                )

                await response(scope, receive, send)
                return

        elif method not in {"GET", "HEAD"}:

            response = JSONResponse(
                status_code=403,
                content={
                    "detail":
                        "Operation unavailable in cloud demo."
                },
            )

            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
