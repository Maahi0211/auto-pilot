"""Jira through Atlassian's official remote MCP server, signed in with OAuth in the browser.

Connecting (once): `start_login()` returns Atlassian's sign-in URL; after you approve, Atlassian
redirects the browser to `REDIRECT_URI` (served by `autopilot serve`, or by a short-lived listener
in `autopilot login jira`), which calls `finish_login()`. Tokens are kept in `atlassian.json` in
the data folder (file mode 600) and refreshed automatically.

Every Jira tool needs the site's `cloudId`; `call()` adds it.
"""

import asyncio
import json
import os
import threading
import time
from typing import Any

from mcp import ClientSession
from mcp.client.auth import OAuthClientProvider
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client
from mcp.shared.auth import (
    AuthorizationCodeResult,
    OAuthClientInformationFull,
    OAuthClientMetadata,
    OAuthToken,
)

from autopilot import config

MCP_URL = os.environ.get("AUTOPILOT_ATLASSIAN_MCP_URL", "https://mcp.atlassian.com/v2/mcp")
REDIRECT_URI = os.environ.get("AUTOPILOT_ATLASSIAN_REDIRECT", "http://localhost:8765/api/jira/callback")


class NotConnected(Exception):
    pass


def _path():
    return config.HOME / "atlassian.json"


def _read() -> dict[str, Any]:
    return json.loads(_path().read_text()) if _path().exists() else {}


def _write(data: dict[str, Any]) -> None:
    config.HOME.mkdir(parents=True, exist_ok=True)
    _path().write_text(json.dumps(data, indent=2))
    _path().chmod(0o600)


def connected() -> bool:
    return bool(_read().get("tokens"))


def site() -> str:
    return _read().get("site_url", "")


def disconnect() -> None:
    _path().unlink(missing_ok=True)


def browse_url(key: str) -> str:
    return f"{site().rstrip('/')}/browse/{key}" if site() else ""


class _Storage:
    """TokenStorage for the MCP SDK, in `atlassian.json`. Expiry is kept as a timestamp."""

    async def get_tokens(self) -> OAuthToken | None:
        saved = _read().get("tokens")
        if not saved:
            return None
        left = int(saved.pop("expires_at", 0) - time.time()) if saved.get("expires_at") else None
        return OAuthToken(**saved, expires_in=max(left, -1) if left is not None else None)

    async def set_tokens(self, tokens: OAuthToken) -> None:
        data = _read()
        saved = tokens.model_dump(exclude_none=True, exclude={"expires_in"})
        if tokens.expires_in:
            saved["expires_at"] = time.time() + int(tokens.expires_in) - 60
        data["tokens"] = saved
        _write(data)

    async def get_client_info(self) -> OAuthClientInformationFull | None:
        saved = _read().get("client")
        return OAuthClientInformationFull.model_validate(saved) if saved else None

    async def set_client_info(self, client_info: OAuthClientInformationFull) -> None:
        data = _read()
        data["client"] = client_info.model_dump(mode="json", exclude_none=True)
        _write(data)


class _Provider(OAuthClientProvider):
    async def _initialize(self) -> None:
        await super()._initialize()
        if self.context.current_tokens:  # so an expired token is refreshed, not sent
            self.context.update_token_expiry(self.context.current_tokens)


def _provider(redirect_handler, callback_handler) -> _Provider:
    metadata = OAuthClientMetadata(
        client_name="Auto-Pilot",
        redirect_uris=[REDIRECT_URI],
        grant_types=["authorization_code", "refresh_token"],
        response_types=["code"],
        token_endpoint_auth_method="none",
    )
    return _Provider(MCP_URL, metadata, _Storage(), redirect_handler, callback_handler)


async def _not_connected(_: str) -> None:
    raise NotConnected()


async def _no_callback() -> AuthorizationCodeResult:
    raise NotConnected()


async def _session_call(provider: _Provider, tool: str, args: dict[str, Any]) -> Any:
    from autopilot.mcp_tools import decode

    async with create_mcp_http_client(auth=provider) as http:
        async with streamable_http_client(MCP_URL, http_client=http) as (read, write, *_):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return decode(await session.call_tool(tool, args))


def _unwrap(exc: BaseException) -> BaseException:
    while isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        exc = exc.exceptions[0]
    return exc


def _run(provider: _Provider, tool: str, args: dict[str, Any]) -> Any:
    from autopilot.mcp_tools import ToolError

    try:
        return asyncio.run(_session_call(provider, tool, args))
    except BaseException as exc:  # the MCP client wraps errors in exception groups
        inner = _unwrap(exc)
        if isinstance(inner, NotConnected):
            raise ToolError("Jira is not connected: click Connect Jira in Settings") from None
        if isinstance(inner, Exception) and inner is not exc:
            raise inner from None
        raise


def call(tool: str, **args: Any) -> Any:
    """Call a Jira tool on Atlassian's MCP server, as the signed-in user."""
    from autopilot.mcp_tools import ToolError

    if not connected():
        raise ToolError("Jira is not connected: click Connect Jira in Settings")
    provider = _provider(_not_connected, _no_callback)
    if tool != "getAccessibleAtlassianResources":
        args = {"cloudId": _cloud_id(), **args}
    return _run(provider, tool, args)


def _cloud_id() -> str:
    data = _read()
    if data.get("cloud_id"):
        return data["cloud_id"]
    answer = call("getAccessibleAtlassianResources")
    resources = (answer.get("data") or answer).get("resources", []) if isinstance(answer, dict) else answer
    sites = [r for r in resources or [] if any(p.get("id") == "jira" for p in r.get("products", []))]
    if not sites:
        sites = resources or []
    if not sites:
        from autopilot.mcp_tools import ToolError

        raise ToolError("this Atlassian account has no Jira site")
    data = _read() | {
        "cloud_id": sites[0].get("cloudId") or sites[0].get("id"),
        "site_url": sites[0].get("url", ""),
    }
    _write(data)
    return data["cloud_id"]


# Signing in


class _Login:
    """One sign-in in progress: the thread doing the OAuth flow, and the code it waits for."""

    def __init__(self) -> None:
        self.url = ""
        self.result: AuthorizationCodeResult | None = None
        self.error = ""
        self.done = threading.Event()
        self.have_url = threading.Event()
        self.have_code = threading.Event()

    async def redirect(self, url: str) -> None:
        self.url = url
        self.have_url.set()

    async def callback(self) -> AuthorizationCodeResult:
        for _ in range(10 * 60 * 4):  # wait up to 10 minutes for the browser
            if self.have_code.is_set():
                assert self.result
                return self.result
            await asyncio.sleep(0.25)
        raise TimeoutError("Atlassian sign-in timed out")

    def run(self) -> None:
        try:
            _run(_provider(self.redirect, self.callback), "getAccessibleAtlassianResources", {})
            data = _read()
            data.pop("cloud_id", None)
            _write(data)
            _cloud_id()  # remember the site now, so the first Jira call is quick
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__
        finally:
            self.done.set()
            self.have_url.set()


_login: _Login | None = None


def start_login() -> str:
    """Start signing in. Returns the URL to open, or "" if the stored sign-in still works."""
    global _login
    _login = _Login()
    threading.Thread(target=_login.run, daemon=True).start()
    _login.have_url.wait(timeout=60)
    if _login.error:
        raise RuntimeError(f"could not start the Atlassian sign-in: {_login.error}")
    return _login.url


def finish_login(code: str, state: str | None, iss: str | None = None) -> str:
    """The browser came back from Atlassian. Returns "" on success, or what went wrong."""
    if not _login:
        return "no sign-in was in progress; start again from Settings"
    _login.result = AuthorizationCodeResult(code=code, state=state, iss=iss)
    _login.have_code.set()
    _login.done.wait(timeout=60)
    return _login.error
