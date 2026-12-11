from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from autopilot_api import models as m
from autopilot_api.security import Vault, hash_token
from autopilot_api.services import ServiceError
from autopilot_api.settings import Settings

COOKIE = "ap_session"
CSRF_HEADER = "x-autopilot-csrf"


def _session(request: Request) -> Iterator[Session]:
    yield from request.app.state.db.session()


def _vault(request: Request) -> Vault:
    vault: Vault = request.app.state.vault
    return vault


def _settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


Db = Annotated[Session, Depends(_session)]
Secrets = Annotated[Vault, Depends(_vault)]
Config = Annotated[Settings, Depends(_settings)]


def bearer(request: Request) -> str | None:
    scheme, _, value = request.headers.get("authorization", "").partition(" ")
    return value if scheme.lower() == "bearer" and value else None


def find_token(request: Request, session: Session) -> m.Token | None:
    if value := bearer(request):
        kind = "cli"
    elif value := request.cookies.get(COOKIE):
        kind = "session"
    else:
        return None
    token = session.scalar(
        select(m.Token).where(m.Token.token_hash == hash_token(value), m.Token.kind == kind)
    )
    return token if token and token.expires_at > m.now() else None


def require_user(request: Request, session: Db) -> m.Token:
    token = find_token(request, session)
    if token is None:
        raise ServiceError(401, "sign in first")
    # A browser sends the cookie by itself; only our own pages can add this header.
    unsafe = request.method not in ("GET", "HEAD", "OPTIONS")
    if token.kind == "session" and unsafe and request.headers.get(CSRF_HEADER) != "1":
        raise ServiceError(403, "missing CSRF header")
    return token


def require_runner(request: Request, session: Db) -> m.Runner:
    value = bearer(request)
    runner = value and session.scalar(
        select(m.Runner).where(m.Runner.token_hash == hash_token(value), ~m.Runner.revoked)
    )
    if not runner:
        raise ServiceError(401, "unknown or revoked runner")
    return runner


CurrentRunner = Annotated[m.Runner, Depends(require_runner)]
