# Auto-Pilot Architecture

> **Your backlog. On autopilot.**
> This is the canonical architecture document. Detailed notes in [docs/](docs/Home.md) add to it and must not contradict it.

**Status as of 2026-12-11: MVP built (M1 to M5) for Claude Code.** CLI, web portal, API, runner, Jira and GitHub connections and draft pull requests work end to end against stand-in Jira and GitHub servers; **not yet verified against real Jira or GitHub.** Not built: scheduling, reviewing other people's PRs, CI repair. Codex is deferred. Where the code differs from this design, see section 31.

Status labels used below:

| Label | Meaning |
|---|---|
| **Accepted** | Decided and recorded in an ADR. Not yet built. |
| **Proposed** | Preferred design that depends on a verification task. |
| **Implemented** | Exists in the repository and is tested. Only what the status line above lists; see [Code-Map](docs/03-Development/Code-Map.md). |

Unless marked otherwise, a section is **Accepted**.

---

## 1. Project overview and goals

Auto-Pilot orchestrates existing coding agents (Claude Code, Codex CLI) to take a Jira issue to a reviewed, draft GitHub pull request. It is not a coding agent. It owns the workflow around one: intake, isolation, validation, review, approval, publishing and history.

Goals:

1. One reliable path from Jira issue to draft PR, started from the CLI or the portal.
2. Deterministic validation decides whether work passed. Agent claims never do.
3. A human approves risky work and every merge.
4. Provider credentials never leave the machine that runs the agent.
5. Runs locally with no paid cloud infrastructure and no LLM API key.

## 2. Functional requirements

| ID | Requirement | Milestone |
|---|---|---|
| FR-1 | Discover and filter Jira issues (project, sprint, priority, status, assignee, type) | M4 |
| FR-2 | Analyse requirements; flag ambiguity, dependencies, blockers | M4, M6 |
| FR-3 | Explainable complexity, risk and eligibility scores | M6 |
| FR-4 | Execute an issue: plan, implement, test, validate, review, repair, draft PR, Jira update | M2 to M4 |
| FR-5 | Prevent duplicate active execution of an issue | M3 |
| FR-6 | Human approval: approve, reject, cancel, request revision | M3 |
| FR-7 | Same operations and history from CLI and portal | M4, M5 |
| FR-8 | Timezone-aware scheduled automation with limits | M6 |
| FR-9 | Review Auto-Pilot and human PRs with structured findings | M6 |
| FR-10 | Repair failed CI and actionable review comments, bounded | M6 |
| FR-11 | Analytics from recorded data only | M7 |

## 3. Non-functional requirements

| ID | Requirement | Target |
|---|---|---|
| NFR-1 | Recovery | A killed runner resumes or fails the run cleanly; no duplicate PR or Jira comment |
| NFR-2 | Cancellation | Agent process tree terminated within 10 s of the runner receiving it |
| NFR-3 | Event latency | Runner event visible in CLI or portal within 2 s locally |
| NFR-4 | Isolation | A run cannot write outside its workspace (verified by test) |
| NFR-5 | Auditability | Every approval, publish and policy decision is recorded with its actor |
| NFR-6 | Portability | macOS first, Linux second. Windows only through WSL2 |
| NFR-7 | Operability | One command starts the control plane; one starts the runner |

## 4. Scope

**MVP:** one organization, one user, one local runner, concurrency 1, repositories the user trusts, manual task selection, draft PRs.

**After MVP:** scheduling, PR review, CI repair, eligibility scoring, analytics.

**Out of scope:** building a coding agent or model; automatic merging; hosted multi-tenant SaaS; running untrusted third-party repositories; sharing one person's AI subscription with other users; token or cost metrics the CLI does not report reliably.

## 5. Technology stack and rationale

| Component | Choice | Notes |
|---|---|---|
| Portal | Next.js (App Router), TypeScript, Tailwind, shadcn/ui, Lucide | As briefed |
| Portal state and data | TanStack Query and Table, React Hook Form + Zod | Zustand only if real cross-page client state appears |
| Portal viewers | Recharts, React Flow, Monaco diff, xterm.js | Added when the page that needs them is built |
| Backend | Python 3.13, FastAPI, Pydantic, SQLAlchemy, Alembic | |
| CLI | Typer, Rich, HTTPX | |
| Orchestration | LangGraph | [ADR-0002](docs/05-Decisions/ADR-0002-LangGraph-Orchestrator.md) |
| AI execution | Claude Code first, Codex second | [ADR-0003](docs/05-Decisions/ADR-0003-Coding-CLI-Execution.md) |
| Database | PostgreSQL | [ADR-0006](docs/05-Decisions/ADR-0006-Persistence.md) |
| Queue and scheduler | **PostgreSQL** (`SKIP LOCKED` + leases) and an in-process scheduler loop | Replaces Redis, Celery, Celery Beat. [ADR-0007](docs/05-Decisions/ADR-0007-Job-Coordination.md) |
| Workflow checkpoints | **SQLite on the runner** | Replaces the PostgreSQL checkpointer. [ADR-0006](docs/05-Decisions/ADR-0006-Persistence.md) |
| Workspaces | **Plain checkout with git data kept outside** | Not worktrees. [ADR-0008](docs/05-Decisions/ADR-0008-Workspace-Isolation.md) |
| Validation sandbox | OCI container | Needs a container runtime (not installed yet) |
| Jira | REST API v3 with API token | [ADR-0010](docs/05-Decisions/ADR-0010-Integrations.md) |
| GitHub | REST API with fine-grained token; `git` for push | No `gh` dependency. GitHub App later |
| Live events | Server-Sent Events | |
| Tooling | uv, pnpm, Ruff, pytest, ESLint, Prettier, Vitest, Playwright | |
| Observability | Structured JSON logs; OpenTelemetry after MVP | |
| Docs | Markdown, Obsidian-compatible | [ADR-0009](docs/05-Decisions/ADR-0009-Obsidian-Documentation.md) |

## 6. High-level architecture

### System context

```mermaid
flowchart LR
    Dev([Developer]) --> AP[Auto-Pilot]
    AP --> Jira[Jira Cloud]
    AP --> GH[GitHub]
    AP --> Agents[Claude Code / Codex CLI on the runner machine]
    Agents --> Vendors[Model providers]
```

### Component architecture

```mermaid
flowchart TD
    Portal[Portal - Next.js] -->|REST + SSE| API
    CLI[CLI - Typer] -->|REST + SSE| API

    subgraph Control[Control plane]
        API[FastAPI]
        Sched[Scheduler loop]
        Outbox[Outbox worker]
    end

    API --> DB[(PostgreSQL)]
    Sched --> DB
    Outbox --> DB
    Outbox --> Jira[Jira Cloud]
    API --> Jira

    Runner[Runner daemon] -->|outbound HTTPS: claim, heartbeat, events| API

    subgraph Machine[Runner machine]
        Runner --> Engine[Engine - LangGraph]
        Engine --> CP[(SQLite checkpoints)]
        Engine --> Provider[Provider interface]
        Provider --> Claude[Claude Code]
        Provider --> Codex[Codex CLI]
        Engine --> WS[Run workspace clone]
        Engine --> Val[Validation container]
        Engine --> Pub[Trusted publisher]
    end

    Pub --> GH[GitHub]
```

## 7. Component responsibilities

| Component | Owns | Must not |
|---|---|---|
| **API** (control plane) | Auth, tasks, runs, approvals, policies, jobs, events, Jira reads and writes, scheduling | Execute agents or repository code; hold provider credentials |
| **Runner** | Claim jobs, run graphs, manage workspaces, stream events | Reach the database; decide policy exceptions |
| **Engine** (library used by the runner) | Graphs, providers, workspace, validation, publisher | Call the control plane except through an injected interface |
| **CLI** and **Portal** | Presentation and input | Contain business rules |

Naming: the brief called the backend "Auto-Pilot Core" and also had a `packages/core` library. To avoid the clash, the backend is **API** and the library is **engine**.

## 8. LangGraph workflow design

Six small graphs: discovery, eligibility, implementation, PR review, CI repair, feedback resolution. Only **implementation** is in the MVP.

### Implementation graph

```mermaid
flowchart TD
    Start([Start]) --> Load[Load ticket snapshot]
    Load --> Prep[Prepare workspace]
    Prep --> Base[Baseline validation]
    Base --> Analyse[Analyse - read only]
    Analyse --> Elig{Eligible?}
    Elig -->|No| Clarify([Needs clarification])
    Elig -->|Yes| Plan[Plan - read only]
    Plan --> NeedPlan{Plan approval required?}
    NeedPlan -->|Yes| WaitPlan[Interrupt]
    NeedPlan -->|No| Impl[Implement and write tests]
    WaitPlan -->|Approve| Impl
    WaitPlan -->|Revise| Plan
    WaitPlan -->|Reject| Rejected([Rejected])
    Impl --> Validate[Validate in container]
    Validate -->|Pass| Review[Independent review - read only]
    Validate -->|Fail| Budget{Repair budget left?}
    Review -->|Pass| Policy[Policy check on final diff]
    Review -->|Blocking findings| Budget
    Budget -->|Yes| Repair[Repair]
    Budget -->|No| Failed([Failed])
    Repair --> Validate
    Policy -->|Clean| Publish[Publish branch and draft PR]
    Policy -->|Sensitive change| WaitDiff[Interrupt]
    Policy -->|Forbidden change| Failed
    WaitDiff -->|Approve| Publish
    WaitDiff -->|Revise| Repair
    WaitDiff -->|Reject| Rejected
    Publish --> Report([PR created])
```

**As implemented** (`engine/workflow/`): the workspace is created before the graph starts; the successful end is `ready_to_publish` (a patch) until the publisher exists; an empty change goes to repair; forbidden changes are detected before any test runs; a `finish` node saves the patch. A usage limit raises out of the node, so the checkpoint stays before it and `resume` repeats only that step.

Differences from the briefed graph, and why:

- **Baseline validation** before any change, so failures that already exist are not blamed on the agent or "repaired".
- **Second approval gate on the final diff.** Protected paths, dependency changes and migrations are only knowable after implementation.
- **Jira update moved to the control plane.** The runner reports `pr_created`; the API updates Jira through an outbox. The runner needs no Jira credential.
- Validation and review share **one repair budget** (default 3). A human revision grants one extra attempt.

### Node contract

State is a typed, JSON-serializable model. Large content (diffs, logs) is stored as artifact files; state holds paths and SHA-256 hashes.

| Node | Reads | Writes | Side effect |
|---|---|---|---|
| load_ticket | job payload | ticket snapshot | none |
| prepare_workspace | repo ref, base SHA | workspace path | clone |
| baseline | commands | baseline results | container |
| analyse | ticket, workspace | eligibility, questions | agent (read-only) |
| plan | analysis, feedback | plan artifact, hash | agent (read-only) |
| implement / repair | plan, findings | tree hash, diff | agent (write) |
| validate | commands, workspace | results | container |
| review | ticket, diff | findings | agent (read-only) |
| policy | diff, policies | verdict | none |
| publish | diff, tree hash | branch, commit, PR | **git push, GitHub API** |

### Durability rules

- `thread_id` is the run ID.
- LangGraph re-runs an interrupted node **from its start** on resume. Approval nodes therefore contain only the `interrupt()` call and do nothing before it.
- Each side effect has its own node and checks whether it already happened (branch exists, PR exists for that head).
- An approval records the hash of the plan or diff it approved. A different hash voids it.
- Checkpoints do not preserve files. On resume the runner recomputes the workspace tree hash. On mismatch it restores from the saved patch or fails the run.
- An interrupt ends the job and frees capacity. The decision creates a `resume` job pinned to the same runner.

## 9. AI provider abstraction

```python
class CodingAgentProvider(Protocol):
    name: str

    def probe(self) -> ProviderStatus: ...  # installed, version, auth, capabilities
    def run(
        self, request: AgentRequest, on_event: EventSink, cancel: CancelToken
    ) -> AgentResult: ...
```

`AgentRequest` carries `mode` (`analyse`, `plan`, `implement`, `review`, `repair`), prompt, workspace, optional output JSON Schema, timeout and optional session ID. `AgentResult` carries status, parsed output, session ID, duration and an `error_category`:

`not_installed` · `not_authenticated` · `usage_limited` · `timeout` · `cancelled` · `invalid_output` · `permission_denied` · `crashed` · `unknown`

Rules:

- Arguments are passed as a list, never through a shell. Ticket text goes on **stdin**.
- The child process gets an allowlisted environment.
- `usage_limited` parks the run and pauses claiming for that provider. It does not consume the repair budget.
- No permission-bypass flags, ever.
- Provider choice is per stage and either provider alone is sufficient.

The Claude Code profile was **verified** on 2.1.337 by AP-0004 ([[Claude-Code-Integration]]). The Codex profile stays **Proposed** until AP-0005.

- Check how the process ended before reading the result event: a Claude Code run killed on timeout exits 143 but still emits `success` with partial output.

| Provider | Read-only stages | Write stages |
|---|---|---|
| Claude Code | `-p --restricted --strict-mcp-config --tools "Read,Glob,Grep" --permission-prompts none --output-format stream-json --verbose --json-schema …` | Same, adding `Edit,Write` and `--permission-mode acceptEdits` |
| Codex | `exec --sandbox read-only --json --ignore-user-config --output-schema …` | `exec --sandbox workspace-write --json --ignore-user-config` |

For Claude Code the agent gets **no shell**. The validation engine runs commands and feeds results to the repair stage. `--bare` is not usable because it ignores subscription sign-in.

### Subscription use

Anthropic's terms do not allow a product to route requests through consumer plan credentials on behalf of its users, and plan limits assume ordinary individual use. Therefore: **a runner has one owner and claims only jobs that owner created, including automations they own.** Team or hosted use needs each member's own runner and sign-in, or API-key providers. Unattended scheduling on a personal plan should be re-checked against current terms before milestone M6. See [[Claude-Code-Integration]].

## 10. Runner architecture

```mermaid
sequenceDiagram
    participant R as Runner
    participant A as API
    R->>A: register with one-time code
    A-->>R: runner ID and scoped token
    loop every 15 s
        R->>A: heartbeat with capabilities
        A-->>R: cancel requests, kill switch
    end
    R->>A: claim job (long poll)
    A-->>R: job, ticket snapshot, policy, lease epoch
    R->>A: events with sequence numbers
    R->>A: renew lease
    R->>A: result with lease epoch
```

- Outbound connections only.
- Lease 60 s, renewed every 15 s. Every write carries the **lease epoch**; stale epochs are rejected. The publisher renews immediately before pushing.
- Events are buffered on disk while the API is unreachable and are deduplicated by `(run_id, seq)`.
- Local layout: `~/.autopilot/{checkpoints.db, runs/<run-id>/{repo.git, workspace, artifacts}}`.
- Workspaces are removed after a terminal state plus a retention period (default 7 days).

## 11. Frontend architecture

- Server components for the shell; client components with TanStack Query for live data.
- Same-origin proxy to the API so the session cookie works with `EventSource`.
- API types generated from OpenAPI.
- Pages: Overview, Jira Tasks, Agent Runs, Pull Requests, Automations, Runners, Repositories, Approvals, Analytics, Settings. **MVP ships Tasks, Runs (with approvals and logs) and a minimal Repositories page.**
- Never executes commands. Renders all ticket, log and agent text as untrusted.

Detail: [[Frontend-Architecture]].

## 12. CLI architecture

`ap` (alias `autopilot`), a thin client over the shared Python API client. `--json` on every read command, `--no-input` for scripts, tokens in the OS keychain.

| Exit code | Meaning |
|---|---|
| 0 | Success |
| 1 | Run failed or was rejected |
| 2 | Usage error |
| 3 | Not authenticated or forbidden |
| 4 | Not found |
| 5 | Conflict, for example an active run already exists |
| 6 | Waiting for approval or clarification |
| 7 | API, runner or coding agent unavailable |

`ap runner start` launches the runner package and `ap doctor` inspects the local machine through the engine; every other command goes through the API.

### Frontend and CLI request flow

```mermaid
sequenceDiagram
    participant U as CLI or Portal
    participant A as API
    participant D as PostgreSQL
    participant R as Runner
    U->>A: POST /api/v1/runs (Idempotency-Key)
    A->>D: insert run and job in one transaction
    A-->>U: 202 run ID
    U->>A: GET /api/v1/runs/{id}/events (SSE)
    R->>A: claim, then post events
    A->>D: append events
    A-->>U: stream events
```

## 13. Backend architecture

A modular monolith. Each domain module has `routes`, `service`, `repository`, `schemas`. Services own transactions; routes hold no business logic. Background work (scheduler, outbox, lease reaper, PR poller) runs as asyncio tasks in the API process, guarded by PostgreSQL advisory locks so a second instance would not duplicate it.

### Repository layout

Present today: `packages/contracts`, `packages/engine`, `packages/cli`, `docs/`. The rest is created when first needed. Tests currently live inside each package.

```text
auto-pilot/
├── apps/
│   ├── api/            FastAPI app and Alembic migrations
│   └── portal/         Next.js
├── packages/
│   ├── contracts/      Pydantic schemas shared by all Python parts
│   ├── client/         Python API client (CLI and runner)
│   ├── engine/         graphs, nodes, providers, policies, workspace,
│   │                   validation, publisher, prompts
│   ├── runner/         daemon
│   └── cli/            Typer app
├── tests/              cross-package integration and end-to-end
├── docker-compose.yml  local PostgreSQL
├── infrastructure/     validation images
└── docs/               this knowledge base
```

Changes from the briefed layout: prompts live inside `engine` so they ship with it; `sdk-python` is `client`; the TypeScript client is generated inside the portal; Jira code lives in `apps/api`, GitHub publishing in `engine`.

## 14. Database design

```mermaid
erDiagram
    ORGANIZATION ||--o{ USER : has
    ORGANIZATION ||--o{ INTEGRATION : has
    ORGANIZATION ||--o{ REPOSITORY : has
    ORGANIZATION ||--o{ TASK : has
    ORGANIZATION ||--o{ RUNNER : has
    USER ||--o{ RUNNER : owns
    REPOSITORY ||--o{ TASK : maps
    TASK ||--o{ AGENT_RUN : attempts
    AGENT_RUN ||--o{ AGENT_STEP : contains
    AGENT_RUN ||--o{ EXECUTION_EVENT : emits
    AGENT_RUN ||--o{ JOB : schedules
    AGENT_RUN ||--o{ APPROVAL : requests
    AGENT_RUN ||--o{ ARTIFACT : produces
    AGENT_RUN ||--o| PULL_REQUEST : opens
    PULL_REQUEST ||--o{ PR_REVIEW : receives
    AUTOMATION_RULE ||--o{ AUTOMATION_FIRING : fires
    RUNNER ||--o{ JOB : leases
    ORGANIZATION ||--o{ AUDIT_LOG : records
    ORGANIZATION ||--o{ WEBHOOK_EVENT : receives
```

- Every tenant table carries `organization_id`; repository-layer queries require it. Row-level security is deferred until there is a second organization.
- Duplicate prevention: partial unique index on `agent_run(task_id)` where status is non-terminal.
- `execution_event` is append-only with unique `(run_id, seq)`.
- Checkpoints are **not** in this database (section 8).

Tables, keys and indexes: [[Database-Design]].

### Task state machine

A task mirrors the issue. It is separate from any execution attempt.

```mermaid
stateDiagram-v2
    [*] --> discovered
    discovered --> ready : mapped to repository
    discovered --> blocked : missing info or dependency
    blocked --> ready : resolved
    ready --> active : run created
    ready --> blocked : new blocker found on sync
    active --> ready : run failed, rejected or cancelled
    active --> blocked : needs clarification
    active --> in_review : PR created
    in_review --> done : completion rule met
    in_review --> ready : PR closed unmerged
    done --> [*]
```

Creating a PR never marks an issue Done. The default completion rule is "PR merged", and Jira status names are mapped per repository.

### Execution state machine

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running : leased
    running --> queued : lease expired, resumable
    running --> awaiting_approval : interrupt
    awaiting_approval --> queued : approved or revise
    awaiting_approval --> rejected : rejected
    running --> parked : provider usage limit
    parked --> queued : retry time reached
    running --> needs_clarification
    running --> pr_created
    running --> failed
    queued --> cancelled
    running --> cancelled
    awaiting_approval --> cancelled
    parked --> cancelled
    pr_created --> [*]
    failed --> [*]
    rejected --> [*]
    cancelled --> [*]
    needs_clarification --> [*]
```

`retry` creates a new run linked to the old one.

## 15. API design

REST under `/api/v1`, OpenAPI as the contract, cursor pagination, RFC 9457 problem responses, `Idempotency-Key` required on run creation and approval decisions. Runner endpoints are a separate router with a separate credential type. Endpoint list: [[API-Design]].

## 16. Authentication and authorization

| Principal | Credential | Scope |
|---|---|---|
| Portal user | Password login, HttpOnly SameSite cookie, CSRF token | Role based |
| CLI user | Revocable personal access token in OS keychain | Same roles |
| Runner | Token issued from a one-time registration code | Own jobs only |

Roles: `owner`, `admin`, `member`, `viewer`. MVP creates one `owner`. The API binds to `127.0.0.1` by default.

```mermaid
sequenceDiagram
    participant U as User
    participant P as Portal or CLI
    participant A as API
    participant R as Runner
    U->>P: log in
    P->>A: credentials
    A-->>P: session cookie or access token
    U->>P: create runner registration code
    P->>A: request code
    A-->>P: one-time code, 10 min expiry
    R->>A: register with code
    A-->>R: runner token (stored hashed server side)
    Note over R: Claude and Codex sign-in stays local and is never sent
```

## 17. Jira and GitHub integrations

**Jira (control plane).** Cloud REST v3, `/rest/api/3/search/jql` with `nextPageToken` paging, email + API token, encrypted at rest. The ticket is snapshotted into the run so later edits do not change what was approved. Writes (comment with a run marker, configurable transition) go through the outbox and are idempotent. OAuth 2.0 (3LO) is deferred. Atlassian MCP is not used, so the agent never gets Jira access.

**GitHub (runner publishes, API observes).** The publisher uses `git` and REST with a fine-grained token limited to selected repositories. A local control plane cannot receive webhooks without a tunnel, so the MVP **polls** PR and check status. Verified, replay-protected webhooks come with milestone M6.

### Jira to PR

```mermaid
sequenceDiagram
    actor D as Developer
    participant A as API
    participant J as Jira
    participant R as Runner
    participant G as GitHub
    D->>A: ap run PROJ-101
    A->>J: fetch issue
    A->>A: snapshot, reserve task, queue job
    R->>A: claim
    R->>R: clone, baseline, analyse, plan
    opt approval required
        R->>A: awaiting approval
        D->>A: approve plan hash
        R->>A: claim resume job
    end
    R->>R: implement, validate, review, policy
    R->>G: push branch, open draft PR
    R->>A: pr_created
    A->>J: comment and transition
```

## 18. Scheduling and job coordination

- **Queue:** `job` table; claim with `FOR UPDATE SKIP LOCKED`, filtered by runner owner, capabilities and pinned runner.
- **Reaper:** expired leases requeue the job (maximum 3 deliveries), then fail the run.
- **Scheduler:** every 30 s, compute due rules from cron expression + IANA timezone. A unique `(rule_id, scheduled_for)` row prevents double firing. A rule with a firing still active is skipped. After downtime, only the most recent missed firing within a grace window runs.
- **Limits:** per run, per day, and concurrent; a global pause switch.

## 19. Workspace and sandbox design

Agent and validation zones are **implemented** and verified for Claude Code (AP-0004, AP-0007). The publisher is not built. Codex stays disabled until AP-0005.

| Zone | Runs | Isolation | Credentials |
|---|---|---|---|
| Agent | Claude Code or Codex | Own checkout without `.git`; Claude: file tools only; Codex: its OS sandbox | Provider's own local sign-in |
| Validation | Repository build and test code | Container, non-root, CPU, memory and time limits, no network during tests | None |
| Publisher | `git` and GitHub API | The run's `repo.git`, outside the agent's reach | GitHub token from keychain |

- **No worktrees, and no `.git` in the workspace.** Each run has a bare clone (`repo.git`) beside a plain checkout, so there are no hooks or configuration for the agent to alter. Git runs with user and system configuration disabled.
- Validation and publishing use the **git tree** recorded after the agent finishes, never the live folder. Ignored files are therefore neither validated nor published.
- The publisher will commit that tree in `repo.git` and push it.
- Dependency installation (`validation.setup`) is a separate container step that runs **once, on the base commit only**, with **unrestricted outbound network** (limiting it to package registries is not built). Its output is merged into each candidate without following symlinks. A change that needs a new dependency cannot pass validation yet.
- `autopilot.yaml`, validation commands and agent instructions are read from the **base branch**, never from the modified workspace.

## 20. Security architecture and threat model

Untrusted: Jira text, repository files, PR comments, logs, agent output.

| Threat | Mitigation | Residual risk |
|---|---|---|
| Prompt injection makes the agent exfiltrate data | No shell or web tools for Claude; no inherited MCP servers; policy enforced in code, not prompts | Model traffic itself leaves the machine |
| Agent inherits the user's MCP connectors and settings | `--restricted --strict-mcp-config`; Codex `--ignore-user-config` | Unverified until AP-0004/0005 |
| Malicious repository config runs hooks (`-p` skips the trust dialog) | Restricted mode; trusted repositories only | Same |
| Agent reads secrets elsewhere on the host | Claude file tools confined to workspace | Codex read confinement unverified; Codex stays experimental until shown |
| Test code steals credentials | Container with no credentials and no network | Container escape |
| Agent weakens its own checks | Commands from base branch; changes to test config, CI, `autopilot.yaml` or lockfiles need diff approval; review checks for removed or skipped tests | Subtle weak assertions |
| Push to protected branch or auto-merge | Publisher only creates `autopilot/*` branches; no merge code; GitHub branch protection | Over-scoped token |
| Secrets in logs or PRs | Redaction before persist; secret scan on final diff | Unknown formats |
| Two runners or a stale runner publish | Leases with epochs; idempotent publish | Narrow window between check and push |
| Runaway usage | Timeouts, bounded retries, daily caps, kill switch | |

Policy precedence: platform > organization > repository. A lower level can only tighten.

## 21. Error handling and recovery

Errors are classified (section 9) plus `validation_failed`, `review_failed`, `policy_blocked`, `publish_failed`, `workspace_lost`. Transient network errors retry with backoff. After a runner restart, unfinished runs resume from the last checkpoint if the workspace hash matches. A killed agent step restarts from a clean tree at the last recorded hash.

## 22. Observability

JSON logs with `run_id`, `job_id` and `step`. The `execution_event` stream is the user-facing record. Metrics are derived from stored runs. Time saved is shown only as an estimate from a user-set figure per issue type. Tracing is added after MVP.

## 23. Deployment architecture

```mermaid
flowchart LR
    subgraph Host[Developer machine]
        subgraph Compose[Docker Compose]
            PG[(PostgreSQL)]
            API[API]
            Portal[Portal]
        end
        Runner[Runner - host process]
        Val[Validation containers]
    end
    Portal --> API --> PG
    Runner --> API
    Runner --> Val
```

The runner runs on the host because provider sign-in lives there (on macOS, in the Keychain).

## 24. Testing strategy

| Level | Covers |
|---|---|
| Unit | Policies, state transitions, parsers, scheduling math |
| Integration | API with real PostgreSQL; engine against temporary git repositories |
| Provider contract | A **fake provider** by default; real CLIs only in opt-in tests that use subscription quota |
| Failure | Kill runner mid-step, expire leases, duplicate requests, stale epochs |
| Security | Escape attempts, injected ticket text, redaction |
| End to end | CLI and Playwright against a sandbox repository and a fake Jira |

Detail: [[Testing-Strategy]].

## 25. Scalability

The design target is one user and a few runs an hour; provider limits are the bottleneck. A PostgreSQL queue is sufficient well beyond that. Later: more runners (resume stays pinned), a shared checkpoint service if runs must migrate, object storage for artifacts.

## 26. Trade-offs

| Chose | Over | Cost accepted |
|---|---|---|
| Validating the recorded tree | Validating the live folder | Ignored files the build needs must be produced by the commands |
| PostgreSQL queue | Redis + Celery | We write lease and scheduling logic |
| Runner-local checkpoints | PostgreSQL checkpointer | A lost runner disk loses in-flight runs |
| Agent without a shell | Agent that runs tests itself | Slower feedback, more repair rounds |
| One bare clone per run | Worktrees | Disk and time (reduced by a local mirror) |
| API token for Jira | OAuth 3LO | User creates and rotates a token |
| Polling | Webhooks | Delay of up to a minute |

## 27. Known limitations

- The workflow ends at a patch; nothing is published.
- Dependencies come from the base commit, so a change that adds one fails validation.
- A failing baseline always stops the run; "no new failures" mode is not built.
- Codex CLI on the current machine is broken, so none of its behaviour is verified here.
- A sleeping laptop runs no schedules.
- Subscription limits can stall runs. Claude Code emits a `rate_limit_event`, but its behaviour at the limit has not been observed.
- Restricted Claude Code did not load the workspace's `CLAUDE.md` or `AGENTS.md`; Auto-Pilot must pass repository instructions itself.
- The MVP is only safe for repositories and Jira projects whose authors you trust.

## 28. MVP scope

`ap run PROJ-101 --agent claude` and the equivalent portal action produce a validated, reviewed draft PR and update Jira, with history visible in both. Codex (`--agent codex`) is part of the MVP and is gated on repairing the install and passing AP-0005. Acceptance criteria: [[Scope]].

## 29. Future enhancements

GitHub App; webhooks; Jira OAuth; multiple runners; API-based providers; standalone SQLite CLI mode; hardened agent containers; row-level security; notifications.

## 30. Detailed documentation

[Home](docs/Home.md) · [Architecture index](docs/01-Architecture/Architecture-Index.md) · [ADR index](docs/05-Decisions/ADR-Index.md) · [Roadmap](docs/00-Project/Roadmap.md) · [Current state](docs/04-Progress/Current-State.md)

## 31. Where the MVP differs from this design

| Design above | What is built | Why |
|---|---|---|
| Long-poll claim | Runner polls every 2 s | simpler; one user |
| CLI token in OS keychain | `~/.autopilot/cli.json`, mode 600 | no extra dependency |
| Runner registers with a one-time code | the signed-in CLI creates the runner and its token | one user, one machine |
| Organization table | none: one owner | add with a second user |
| Idempotency-Key on run creation and approvals | run creation only; approvals are protected by content hash and run state | a repeat is refused |
| Generated portal client, shadcn/ui, Monaco | hand-written types, Tailwind components, plain diff view | fewer dependencies |
| Events at `/runs/{id}/events` as SSE | `/events` returns JSON, `/stream` is SSE | CLI polls, browser streams |
| Token storage | encrypted in the API database ([[ADR-0011-Token-Custody]]) | portal can connect |
| Jira filters (sprint, assignee, type) | open issues of mapped projects, up to 500 | not needed for MVP |
| API modules each with routes, service, repository | `routes/`, `services.py`, `views.py`, `models.py` | small codebase |

