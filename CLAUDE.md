# rules

every code that you write, you have to mention it inside the documentation of md file.

(Record it in `docs/03-Development/Code-Map.md` and in the task document.)

# Auto-Pilot

Orchestration layer that takes a Jira issue to a reviewed draft PR using Claude Code or Codex CLI.
Current phase and status: see `docs/04-Progress/Current-State.md`.

## Read first, in order

1. `ARCHITECTURE.md`
2. `docs/Home.md`
3. `tracker.md` and `docs/04-Progress/Current-State.md`
4. `docs/04-Progress/Dashboard.md`
5. `docs/04-Progress/Next-Steps.md`
6. The active task in `docs/07-Tasks/`
7. Relevant ADRs in `docs/05-Decisions/`

## Mandatory rules

- Read existing documentation before changing anything.
- Inspect the repository before assuming its structure.
- Identify the active task before writing code.
- Respect accepted ADRs. To change one, write a superseding ADR.
- Follow `docs/03-Development/Coding-Standards.md`.
- Do not introduce unnecessary dependencies.
- Do not expose secrets. Never read or copy Claude or Codex credentials.
- Do not bypass security policies or use permission-bypass flags.
- Do not make unrelated changes.
- Write tests for meaningful changes and run the relevant validation.
- Report actual test results, including failures.
- After implementation update: the task document, Code-Map, Dashboard, Current-State, Next-Steps.
- Keep `tracker.md` updated as work progresses: status, check results, what is waiting on the owner, next task.
- Record blockers and technical debt.
- Add a session note in `docs/04-Progress/Sessions/`.
- Never claim unfinished work is complete.
- Ask when a requirement is materially ambiguous.
- Do not commit, push, publish or create external resources without explicit authorization.
