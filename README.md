# Auto-Pilot

**Your backlog. On autopilot.**

Bring your own AI coding agent. Auto-Pilot manages the engineering workflow from Jira issue to reviewed pull request.

> Early version. Jira issue to draft pull request, from the command line or a web portal, using your own Claude Code sign-in. **Not yet verified against real Jira or GitHub.** Codex support is not built yet.

```bash
scripts/start.sh                 # database, API and portal at http://127.0.0.1:3000
source .venv/bin/activate        # in a second terminal
ap login && ap runner start
```

Full steps: [Setup guide](docs/03-Development/Setup-Guide.md).

```bash
./scripts/check.sh
.venv/bin/ap doctor
```

- [Tracker](tracker.md)
- [Architecture](ARCHITECTURE.md)
- [Documentation home](docs/Home.md) (open the `docs/` folder as an Obsidian vault)
- [Current state](docs/04-Progress/Current-State.md)
- [Roadmap](docs/00-Project/Roadmap.md)
