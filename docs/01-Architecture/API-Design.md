---
title: API Design
updated: 2026-12-11
tags: [autopilot, architecture, api]
---

# API Design

Proposed endpoints under `/api/v1`. The generated OpenAPI file becomes the contract once built.

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/login`, `POST /auth/logout`, `GET /me`, `POST/DELETE /tokens` |
| Integrations | `GET/PUT /integrations/{jira,github}`, `POST .../test` |
| Repositories | `GET/POST /repositories`, `GET/PATCH/DELETE /repositories/{id}` |
| Tasks | `GET /tasks`, `POST /tasks/sync`, `GET /tasks/{key}`, `POST /tasks/{key}/analyse` |
| Runs | `POST /runs`, `GET /runs`, `GET /runs/{id}`, `POST /runs/{id}/{cancel,retry}`, `GET /runs/{id}/events` (SSE), `GET /runs/{id}/artifacts` |
| Approvals | `GET /approvals`, `POST /approvals/{id}/{approve,reject,revise}` |
| Pull requests | `GET /pull-requests`, `POST /pull-requests/{id}/{review,fix-ci,resolve-feedback}` |
| Automations | CRUD `/automations`, `POST /automations/{id}/{pause,resume,trigger}` |
| Runners | `POST /runners/registration-codes`, `GET /runners`, `DELETE /runners/{id}` |
| Runner protocol | `POST /runner/register`, `/runner/heartbeat`, `/runner/jobs/claim`, `/runner/jobs/{id}/{renew,events,artifacts,complete}` |
| Analytics | `GET /analytics/summary` |
| Webhooks | `POST /webhooks/github` (M6) |
| Admin | `POST /admin/kill-switch` |

Conventions: ARCHITECTURE.md section 15. Run IDs shown to people are `RUN-<number>`, unique per organization.
