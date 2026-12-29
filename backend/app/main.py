from backend.app.services.audit_service import AuditService

import logging

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import (
    request_validation_exception_handler,
)
from backend.app.core.auth_config import TRUSTED_ORIGINS
from backend.app.services.auth_service import AuthService
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.core.config import (
    DATABASE_PATH,
    EVIDENCE_VAULT,
)

from backend.app.core.database import Database

from backend.app.services.forensic_service import (
    ForensicService,
)

from forensics.timeline.engine import TimelineEngine

from backend.app.core.deployment_config import load_settings


logger = logging.getLogger("forenrecover")

APP_NAME = "ForenRecover"
APP_VERSION = "1.0.0"
API_PREFIX = "/api"

ALLOWED_ORIGINS = sorted(TRUSTED_ORIGINS)


def create_app(
    database_path: Path | None = None,
    evidence_vault: Path | None = None,
) -> FastAPI:

    resolved_database = Path(
        database_path
        if database_path is not None
        else DATABASE_PATH
    ).resolve()

    resolved_vault = Path(
        evidence_vault
        if evidence_vault is not None
        else EVIDENCE_VAULT
    ).resolve()

    @asynccontextmanager
    async def lifespan(application: FastAPI):

        database = Database(resolved_database)

        service = ForensicService(
            database=database,
            vault=resolved_vault,
        )

        if deployment.cloud_demo and database_path is None and evidence_vault is None:
            from backend.app.core.demo_initialization import initialize_demo
            initialize_demo(
                service,
                deployment.runtime_root,
                deployment.demo_username,
                deployment.demo_password,
            )

        application.state.database = database
        application.state.auth_service = AuthService(database)
        application.state.audit_service = AuditService(database)
        application.state.forensic_service = service

        application.state.timeline_engine = (
            TimelineEngine(service)
        )

        logger.info(
            "ForenRecover backend initialized"
        )

        try:
            yield

        finally:
            logger.info(
                "ForenRecover backend stopped"
            )

    deployment = load_settings()

    application = FastAPI(
        docs_url=(
            '/docs' if deployment.api_documentation_enabled
            else None
        ),
        redoc_url=(
            '/redoc' if deployment.api_documentation_enabled
            else None
        ),
        openapi_url=(
            '/openapi.json'
            if deployment.api_documentation_enabled
            else None
        ),
        title=APP_NAME,
        version=APP_VERSION,
        description=(
            "Digital forensics and isolated "
            "ransomware recovery research platform."
        ),
        lifespan=lifespan,
        debug=False,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=[
            "GET",
            "POST",
            "PATCH",
        ],
        allow_headers=[
            "Content-Type",
            "Authorization",
            "X-CSRF-Token",
        ],
    )

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exception):

        if (
            request.url.path == "/api/users"
            or request.url.path.startswith("/api/users/")
        ):
            return JSONResponse(
                status_code=422,
                content={
                    "detail": "Invalid account management request"
                },
            )

        if request.url.path.startswith("/api/auth/"):
            return JSONResponse(
                status_code=422,
                content={
                    "detail": "Invalid authentication request"
                },
            )

        return await request_validation_exception_handler(
            request,
            exception,
        )

    @application.exception_handler(Exception)
    async def unexpected_error(
        request: Request,
        exception: Exception,
    ):

        logger.error(
            "Unhandled application error",
            exc_info=exception,
        )

        from backend.app.core.security import (
            SECURITY_HEADERS,
        )

        headers = (
            {
                name.decode("ascii"): value.decode("ascii")
                for name, value in SECURITY_HEADERS.items()
            }
            if deployment.cloud_demo
            else None
        )

        return JSONResponse(
            status_code=500,
            content={
                "detail": "Internal server error"
            },
            headers=headers,
        )

    if not deployment.cloud_demo:
        @application.get("/", tags=["System"])
        def root():

            return {
                "name": APP_NAME,
                "version": APP_VERSION,
                "description": (
                    "Digital Forensics and "
                    "Ransomware Recovery Platform"
                ),
                "environment": (
                    "cloud-demo"
                    if deployment.cloud_demo
                    else "research-laboratory"
                ),
                "documentation": (
                    "/docs"
                    if deployment.api_documentation_enabled
                    else None
                ),
                "health": "/api/health",
            }

    @application.get(
        "/api/health",
        tags=["System"],
    )
    def health(request: Request):

        try:

            database = request.app.state.database

            with database.read() as connection:

                result = connection.execute(
                    "SELECT 1"
                ).fetchone()[0]

            if result != 1:
                raise RuntimeError(
                    "Database health check failed"
                )

            return {
                "status": "healthy",
                "application": APP_NAME,
                "version": APP_VERSION,
                "database": "connected",
            }

        except Exception:

            logger.exception(
                "Database health check failed"
            )

            return JSONResponse(
                status_code=503,
                content={
                    "status": "unhealthy",
                    "application": APP_NAME,
                    "database": "unavailable",
                },
            )

    from backend.app.api.cases import router as cases_router

    application.include_router(cases_router)

    from backend.app.api.evidence import router as evidence_router

    application.include_router(evidence_router)

    from backend.app.api.investigation import router as investigation_router

    application.include_router(investigation_router)

    from backend.app.api.recovery import router as recovery_router
    from backend.app.api.dashboard import router as dashboard_router

    application.include_router(recovery_router)
    application.include_router(dashboard_router)

    from starlette.middleware.trustedhost import TrustedHostMiddleware
    from backend.app.core.security import (
        ALLOWED_HOSTS,
        RequestSizeLimitMiddleware,
        SecurityHeadersMiddleware,
    )

    application.add_middleware(
        RequestSizeLimitMiddleware,
    )
    if deployment.cloud_demo:
        from backend.app.core.security import (
            CloudReadOnlyMiddleware,
        )

        application.add_middleware(
            CloudReadOnlyMiddleware,
        )

    application.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=ALLOWED_HOSTS,
        www_redirect=False,
    )
    application.add_middleware(
        SecurityHeadersMiddleware,
    )

    from backend.app.api.auth import router as auth_router

    application.include_router(auth_router)

    from backend.app.api.audit import router as audit_router

    application.include_router(audit_router)

    from backend.app.api.users import router as users_router

    application.include_router(users_router)


    if deployment.cloud_demo:
        from backend.app.core.cloud_frontend import (
            install_cloud_frontend,
        )

        install_cloud_frontend(application)

    return application


app = create_app()
