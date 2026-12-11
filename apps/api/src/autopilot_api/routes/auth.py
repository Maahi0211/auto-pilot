import time
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import delete, select

from autopilot_api import models as m
from autopilot_api.routes.deps import COOKIE, CSRF_HEADER, Db, find_token
from autopilot_api.security import check_password, hash_password, hash_token, new_token
from autopilot_api.services import ServiceError, audit

router = APIRouter(prefix="/auth", tags=["auth"])

LIFETIME = {"session": timedelta(days=7), "cli": timedelta(days=90)}
MAX_FAILURES = 5
FAILURE_WINDOW = 300


class Credentials(BaseModel):
    password: SecretStr = Field(min_length=8, max_length=200)
    kind: Literal["session", "cli"] = "session"


def _issue(session: Db, response: Response, kind: str) -> dict[str, str]:
    value = new_token()
    session.add(
        m.Token(token_hash=hash_token(value), kind=kind, expires_at=m.now() + LIFETIME[kind])
    )
    session.commit()
    if kind == "cli":
        return {"token": value}
    response.set_cookie(
        COOKIE,
        value,
        max_age=int(LIFETIME[kind].total_seconds()),
        httponly=True,
        samesite="strict",
    )
    return {}


@router.get("/status")
def status(request: Request, session: Db) -> dict[str, bool]:
    user = session.scalar(select(m.User).limit(1))
    return {
        "setup_required": user is None,
        "authenticated": find_token(request, session) is not None,
        "paused": bool(user and user.paused),
    }


@router.post("/setup")
def setup(body: Credentials, response: Response, session: Db) -> dict[str, str]:
    if session.scalar(select(m.User).limit(1)):
        raise ServiceError(409, "Auto-Pilot is already set up; sign in instead")
    session.add(m.User(id=1, password_hash=hash_password(body.password.get_secret_value())))
    audit(session, "auth.setup", "owner")
    return _issue(session, response, body.kind)


@router.post("/login")
def login(body: Credentials, request: Request, response: Response, session: Db) -> dict[str, str]:
    failures: list[float] = request.app.state.login_failures
    cutoff = time.monotonic() - FAILURE_WINDOW
    failures[:] = [at for at in failures if at > cutoff]
    if len(failures) >= MAX_FAILURES:
        raise ServiceError(429, "too many failed attempts; wait a few minutes")
    user = session.scalar(select(m.User).limit(1))
    if user is None or not check_password(body.password.get_secret_value(), user.password_hash):
        failures.append(time.monotonic())
        raise ServiceError(401, "wrong password")
    return _issue(session, response, body.kind)


@router.post("/logout")
def logout(request: Request, response: Response, session: Db) -> dict[str, bool]:
    token = find_token(request, session)
    if token:
        if token.kind == "session" and request.headers.get(CSRF_HEADER) != "1":
            raise ServiceError(403, "missing CSRF header")
        session.execute(delete(m.Token).where(m.Token.id == token.id))
        session.commit()
    response.delete_cookie(COOKIE)
    return {"ok": True}
