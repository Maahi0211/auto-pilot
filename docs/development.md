# Development

```bash
cd backend
uv sync
uv run pytest -q           # 23 tests, about 20 s
uv run ruff check . && uv run ruff format --check .

cd ../web
npm install
npm run build              # also type-checks
npm run dev                # http://localhost:3000, expects the API on :8765
```

## What the tests cover

- **Real:** the MCP client and our MCP server, git (against a local bare repository), SQLite, the HTTP API.
- **Stand-ins:** GitHub is a fake MCP server (`tests/fake_github_mcp.py`) with the same tool names. Claude is a scripted agent.
- **Not covered by tests:**
  - real GitHub and Jira MCP servers
  - real Claude calls in either mode
  - the web app in a browser (checked by hand and with the screenshot run)

## Useful environment variables

| Variable | Use |
|---|---|
| `AUTOPILOT_HOME` | Data folder (default `~/.autopilot`) |
| `AUTOPILOT_GITHUB_MCP_URL` | Another GitHub MCP server, e.g. a stand-in |
| `AUTOPILOT_GIT_BASE` | Another git host base URL (tests use `file://`) |
| `AUTOPILOT_API` | Where the web app sends `/api` (default `http://127.0.0.1:8765`) |
