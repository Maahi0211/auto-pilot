"""Who may do what, and what never leaves the server."""

import httpx
import pytest
from autopilot_api.jira import Jira, JiraError, adf_to_text, check_site_url
from autopilot_client import load_json
from stand_ins import GITHUB_TOKEN, JIRA_TOKEN


def test_access_rules(stack) -> None:  # type: ignore[no-untyped-def]
    base = f"{stack.url}/api/v1"
    assert httpx.get(f"{base}/runs").status_code == 401
    assert httpx.get(f"{base}/health", headers={"Host": "evil.example"}).status_code == 400

    foreign = {"Origin": "https://evil.example"}
    attempt = httpx.post(f"{base}/auth/setup", json={"password": "taken over!"}, headers=foreign)
    assert attempt.status_code == 403

    stack.connect()
    token = load_json("cli.json")["token"]
    assert httpx.post(f"{base}/auth/setup", json={"password": "another one"}).status_code == 409

    # A browser session must also prove the request came from our own pages.
    browser = httpx.Client(base_url=base)
    assert browser.post("/auth/login", json={"password": "correct horse battery"}).is_success
    cookie = browser.cookies["ap_session"]
    assert cookie != token
    assert browser.get("/runs").is_success
    assert browser.put("/control", json={"paused": True}).status_code == 403
    assert browser.put(
        "/control", json={"paused": False}, headers={"x-autopilot-csrf": "1"}
    ).is_success

    # Runner and user tokens are not interchangeable.
    owner = {"Authorization": f"Bearer {token}"}
    runner_token = stack.api().post("/runners", {"name": "r"})["token"]
    runner = {"Authorization": f"Bearer {runner_token}"}
    assert httpx.get(f"{base}/runs", headers=runner).status_code == 401
    assert httpx.post(f"{base}/runner/claim", headers=owner).status_code == 401
    no_job = httpx.post(f"{base}/runner/jobs/1/credentials", headers=runner, json={"epoch": 1})
    assert no_job.status_code == 409


def test_secrets_are_encrypted_and_never_returned(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    shown = stack.api().get("/integrations")
    stored = str(stack.sql("select config, secret from integration"))
    for secret in (JIRA_TOKEN, GITHUB_TOKEN):
        assert secret not in str(shown)
        assert secret not in stored

    bad = stack.api()._http.put("/integrations/jira", json={"api_token": "oops-a-secret"})
    assert bad.status_code == 422 and "oops-a-secret" not in bad.text
    wrong = stack.api()._http.put("/integrations/github", json={"token": "wrong"})
    assert wrong.status_code == 502 and "rejected" in wrong.text


def test_wrong_passwords_are_throttled(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    url = f"{stack.url}/api/v1/auth/login"
    codes = [httpx.post(url, json={"password": "wrong password"}).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_repeating_a_start_request_creates_one_run(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    api = stack.api()
    key = {"Idempotency-Key": "abc"}
    first = api.post("/runs", {"task_key": "SHOP-1"}, headers=key)
    again = api.post("/runs", {"task_key": "SHOP-1"}, headers=key)
    assert first["id"] == again["id"] and len(api.get("/runs")) == 1


@pytest.mark.parametrize(
    "url", ["http://me.atlassian.net", "https://atlassian.net.evil.example", "https://localhost"]
)
def test_jira_token_goes_only_to_jira_cloud(url: str) -> None:
    with pytest.raises(JiraError):
        check_site_url(url, allow_any=False)


def test_jira_text_and_issue_keys() -> None:
    assert check_site_url("me.atlassian.net/", allow_any=False) == "https://me.atlassian.net"
    item = {"type": "listItem", "content": [{"type": "text", "text": "one"}]}
    assert adf_to_text({"type": "doc", "content": [item]}) == "- one\n"
    with pytest.raises(JiraError):
        Jira("https://me.atlassian.net", "a", "b").issue("../../myself")


def test_jira_search_follows_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[dict[str, str]] = []

    def call(self: Jira, method: str, path: str, **kwargs: object) -> object:
        params = dict(kwargs["params"])  # type: ignore[call-overload]
        seen.append(params)
        number = len(seen)
        page = {"issues": [{"key": f"SHOP-{number}", "fields": {"project": {"key": "SHOP"}}}]}
        return page | ({"nextPageToken": f"page-{number + 1}"} if number < 3 else {})

    monkeypatch.setattr(Jira, "_call", call)
    jira = Jira("https://me.atlassian.net", "a", "b")
    issues = jira.open_issues(["SHOP", 'BAD" OR project != "'])
    assert [i.key for i in issues] == ["SHOP-1", "SHOP-2", "SHOP-3"]
    assert [p.get("nextPageToken") for p in seen] == [None, "page-2", "page-3"]
    assert 'project in ("SHOP")' in seen[0]["jql"] and "BAD" not in seen[0]["jql"]
