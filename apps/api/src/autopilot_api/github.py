"""The parts of GitHub REST that the control plane uses. Pushing is the runner's job."""

from typing import Any

import httpx


class GitHubError(RuntimeError):
    pass


class GitHub:
    def __init__(self, api_url: str, token: str) -> None:
        self._api = api_url
        self._token = token

    def _get(self, path: str, **params: Any) -> Any:
        try:
            response = httpx.get(
                f"{self._api}{path}",
                params=params or None,
                timeout=30,
                headers={
                    "Authorization": f"Bearer {self._token}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                    "User-Agent": "auto-pilot",
                },
            )
        except httpx.HTTPError as exc:
            raise GitHubError(f"GitHub could not be reached: {exc}") from exc
        if response.status_code == 401:
            raise GitHubError("GitHub rejected the token")
        if response.status_code == 404:
            raise GitHubError("not found on GitHub, or the token has no access to it")
        if response.is_error:
            raise GitHubError(f"GitHub answered {response.status_code}")
        return response.json()

    def login(self) -> str:
        return str(self._get("/user")["login"])

    def repository(self, full_name: str) -> dict[str, Any]:
        data: dict[str, Any] = self._get(f"/repos/{full_name}")
        return data

    def has_file(self, full_name: str, path: str, ref: str) -> bool:
        try:
            self._get(f"/repos/{full_name}/contents/{path}", ref=ref)
        except GitHubError as exc:
            if "not found" in str(exc):
                return False
            raise
        return True

    def repositories(self) -> list[str]:
        data = self._get("/user/repos", per_page=100, sort="pushed")
        return [item["full_name"] for item in data]

    def pull_state(self, full_name: str, number: int) -> str:
        data = self._get(f"/repos/{full_name}/pulls/{number}")
        if data.get("merged"):
            return "merged"
        return "closed" if data.get("state") == "closed" else "open"
