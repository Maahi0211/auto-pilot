"""Application factory and entry point. Binds to this machine only."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import uvicorn
from autopilot_contracts.states import IllegalTransition
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint
from starlette.middleware.trustedhost import TrustedHostMiddleware

from autopilot_api.background import Scheduler
from autopilot_api.db import Database
from autopilot_api.github import GitHubError
from autopilot_api.jira import JiraError
from autopilot_api.routes import auth, runner, user
from autopilot_api.security import Vault
from autopilot_api.services import ServiceError
from autopilot_api.settings import Settings, load_settings

LOCAL_HOSTS = ("127.0.0.1", "localhost")


def _error(status: int, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status)


def create_app(settings: Settings) -> FastAPI:
    db = Database(settings.database_url)
    vault = Vault(settings.secret_key)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        db.migrate()
        scheduler = Scheduler(db, vault, settings)
        if settings.background:
            scheduler.start()
        try:
            yield
        finally:
            if settings.background:
                scheduler.stop()
            db.engine.dispose()

    app = FastAPI(title="Auto-Pilot", version="0.1.0", lifespan=lifespan)
    app.state.db = db
    app.state.vault = vault
    app.state.settings = settings
    app.state.login_failures = []
    # Refuses other host names, which blocks DNS rebinding from a web page.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(LOCAL_HOSTS))

    @app.middleware("http")
    async def local_pages_only(request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Browsers send Origin on writes. Only pages served from this machine may write.
        origin = request.headers.get("origin")
        unsafe = request.method not in ("GET", "HEAD", "OPTIONS")
        if unsafe and origin and urlsplit(origin).hostname not in LOCAL_HOSTS:
            return _error(403, "requests from other websites are refused")
        return await call_next(request)

    @app.exception_handler(ServiceError)
    def service_error(_: Request, exc: ServiceError) -> JSONResponse:
        return _error(exc.status, str(exc))

    @app.exception_handler(JiraError)
    @app.exception_handler(GitHubError)
    def upstream_error(_: Request, exc: Exception) -> JSONResponse:
        return _error(502, str(exc))

    @app.exception_handler(IllegalTransition)
    def transition_error(_: Request, exc: IllegalTransition) -> JSONResponse:
        return _error(409, str(exc))

    @app.exception_handler(RequestValidationError)
    def invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        # The default response echoes the input, which can be a password or token.
        problems = "; ".join(
            f"{'.'.join(map(str, e['loc'][1:]))}: {e['msg']}" for e in exc.errors()
        )
        return _error(422, problems)

    @app.get("/api/v1/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    for router in (auth.router, user.router, runner.router):
        app.include_router(router, prefix="/api/v1")
    return app


def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = load_settings()
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_level="info")
