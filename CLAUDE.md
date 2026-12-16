# rules

Every piece of code you write must be documented in a markdown file: record it in `docs/code-map.md`.

# Auto-Pilot

GitHub and Jira issues to pull requests, with Claude. Read `README.md`, then `docs/how-it-works.md`.

- Backend: `backend/` (Python; `uv run pytest -q`, `uv run ruff check .`)
- Web app: `web/` (Next.js; `npm run build`)
- Keep it simple. Don't add a dependency, service or layer without a clear need.
- Use MCP for GitHub and Jira, not hand-written API calls.
- The agent must never get shell access, and Auto-Pilot never merges without the user's action.
- Never read or print tokens or keys, or the user's `.env`.
- Record decisions in `docs/decisions.md`.
- Don't commit or push unless asked.
