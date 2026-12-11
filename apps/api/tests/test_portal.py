"""The same flow, clicked through in a real browser.

Opt in with AUTOPILOT_BROWSER_TESTS=1 after installing the browser:

    PLAYWRIGHT_BROWSERS_PATH=.tools/browsers .venv/bin/playwright install chromium
"""

import os
import shutil
import signal
import socket
import subprocess
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from stand_ins import GITHUB_TOKEN, JIRA_TOKEN, REPOSITORY

pytestmark = [
    pytest.mark.browser,
    pytest.mark.skipif(
        os.environ.get("AUTOPILOT_BROWSER_TESTS") != "1", reason="set AUTOPILOT_BROWSER_TESTS=1"
    ),
]

ROOT = Path(__file__).parents[3]
PORTAL = ROOT / "apps" / "portal"


@pytest.fixture
def portal(stack) -> Iterator[str]:  # type: ignore[no-untyped-def]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    node = shutil.which("node")
    assert node, "node is required"
    process = subprocess.Popen(
        [node, "node_modules/next/dist/bin/next", "dev", "-H", "127.0.0.1", "-p", str(port)],
        cwd=PORTAL,
        env=os.environ | {"AUTOPILOT_API_URL": stack.url, "NEXT_TELEMETRY_DISABLED": "1"},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 90
        while True:
            try:
                httpx.get(f"{url}/tasks", timeout=60).raise_for_status()
                break
            except httpx.HTTPError:
                assert process.poll() is None and time.monotonic() < deadline, "portal failed"
                time.sleep(0.5)
        yield url
    finally:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=30)


def test_issue_to_pull_request_in_the_browser(stack, portal: str, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    from playwright.sync_api import expect, sync_playwright

    shots = Path(os.environ.get("AUTOPILOT_SCREENSHOTS") or tmp_path)
    shots.mkdir(parents=True, exist_ok=True)
    expect.set_options(timeout=30_000)
    stop = threading.Event()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        problems: list[str] = []
        page.on("pageerror", lambda error: problems.append(str(error)))

        page.goto(portal)
        page.get_by_label("Password", exact=False).first.fill("browser password")
        page.get_by_label("Repeat password").fill("browser password")
        page.get_by_role("button", name="Create password").click()

        page.get_by_role("link", name="Settings").click()
        page.get_by_label("Site address").fill(stack.services.url)
        page.get_by_label("Account email").fill("sam@example.com")
        page.get_by_label("API token").fill(JIRA_TOKEN)
        page.get_by_role("button", name="Connect Jira").click()
        expect(page.get_by_text("as Sam Owner")).to_be_visible()
        page.get_by_label("Fine-grained personal access token").fill(GITHUB_TOKEN)
        page.get_by_role("button", name="Connect GitHub").click()
        expect(page.get_by_text("Connected as sam")).to_be_visible()
        page.screenshot(path=shots / "1-settings.png", full_page=True)

        page.get_by_role("link", name="Repositories").click()
        page.get_by_label("GitHub repository").fill(REPOSITORY)
        page.get_by_label("Jira project key").fill("SHOP")
        page.get_by_role("button", name="Add repository").click()
        expect(page.get_by_text(f"Added {REPOSITORY}.")).to_be_visible()

        page.get_by_role("link", name="Tasks").click()
        page.get_by_role("button", name="Sync from Jira").click()
        expect(page.get_by_text("Greet customers by name")).to_be_visible()
        page.screenshot(path=shots / "2-tasks.png", full_page=True)

        # A runner registered the way `ap runner register` does it.
        browser_cookie = {c["name"]: c["value"] for c in page.context.cookies()}
        token = httpx.post(
            f"{stack.url}/api/v1/runners",
            json={"name": "laptop"},
            cookies=browser_cookie,
            headers={"x-autopilot-csrf": "1"},
        ).json()["token"]

        from autopilot_client import ApiClient
        from autopilot_runner.daemon import Daemon
        from stand_ins import ScriptedAgent, ScriptedValidator

        runner = Daemon(
            ApiClient(stack.url, token),
            stack.home / "browser-runner",
            {"claude": ScriptedAgent()},
            ScriptedValidator,
            poll_seconds=0.2,
        )
        worker = threading.Thread(target=runner.run_forever, daemon=True)
        runner.stopping = stop
        worker.start()
        try:
            page.get_by_role("row", name="SHOP-1").get_by_role("button", name="Run").click()
            expect(page.get_by_text("Approve the plan?")).to_be_visible()
            expect(page.get_by_text("▸ plan")).to_be_visible()  # the live log arrived
            page.screenshot(path=shots / "3-approval.png", full_page=True)

            page.get_by_role("button", name="Approve").click()
            expect(page.get_by_role("link", name="Open draft pull request")).to_be_visible()
            expect(page.get_by_text("draft pull request: https://")).to_be_visible()
            page.screenshot(path=shots / "4-pull-request.png", full_page=True)

            page.get_by_role("link", name="Runs", exact=True).click()
            expect(page.get_by_role("columnheader", name="Pull request")).to_be_visible()
            page.emulate_media(color_scheme="dark")
            page.set_viewport_size({"width": 420, "height": 800})
            page.screenshot(path=shots / "5-runs-narrow-dark.png", full_page=True)
        finally:
            stop.set()
            worker.join(timeout=20)
        browser.close()

    assert not problems, problems
    assert len(stack.services.pulls) == 1 and stack.services.pulls[0]["draft"]
