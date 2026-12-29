from starlette.responses import JSONResponse


# Allow 50 MiB evidence plus multipart overhead.
MAX_REQUEST_BODY_BYTES = 51 * 1024 * 1024

ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
    "testserver",
]

SECURITY_HEADERS = {
    b"x-content-type-options": b"nosniff",
    b"x-frame-options": b"DENY",
    b"referrer-policy": b"no-referrer",
    b"cache-control": b"no-store",
    b"permissions-policy": (
        b"camera=(), microphone=(), geolocation=()"
    ),
}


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
