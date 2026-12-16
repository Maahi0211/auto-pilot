// Calls to the Auto-Pilot API (proxied to the Python server, see next.config.ts).

export type Repo = { name: string; jira_project: string };
export type GitHubRepo = { name: string; private: boolean; description: string; pushed_at: string };
export type Issue = { ref: string; source: "github" | "jira"; repo: string; title: string; body: string; url: string };
export type Pull = { number: number; title: string; url: string; branch: string; draft: boolean; by_autopilot: boolean };
export type Run = {
  id: number;
  kind: "issue" | "task" | "question" | "review" | "autopilot" | "merge";
  repo: string;
  target: string;
  status: "queued" | "running" | "done" | "failed";
  log: string;
  pr_url: string;
  result: string;
  created_at: number;
};
export type Settings = {
  mode: "claude_code" | "api";
  model: string;
  anthropic_api_key: string;
  github_token: string;
  jira_jql: string;
  jira_connected: boolean; // signed in to Atlassian (OAuth)
  jira_site: string;
  schedule_enabled: boolean;
  schedule_cron: string;
  schedule_max_issues: number;
  next_run: string | null;
};

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((d) => d.msg).join("; ") : `Request failed (${response.status})`);
  }
  return data as T;
}

export const repoPath = (name: string) => `/repos/${name}`;
