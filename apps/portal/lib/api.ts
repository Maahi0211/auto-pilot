export type Run = {
  id: string;
  task_key: string;
  title: string;
  repository: string;
  status: string;
  step: string;
  detail: string;
  cancel_requested: boolean;
  retry_of: string | null;
  pr_url: string | null;
  pr_state: string | null;
  created_at: string;
  updated_at: string;
};

export type RunDetail = Run & {
  description: string;
  approval: { kind: "plan" | "diff"; hash: string; content: string } | null;
  artifacts: Record<string, string>;
  jira_updates: { kind: string; sent: boolean; error: string }[];
};

export type Task = {
  key: string;
  title: string;
  state: string;
  jira_status: string;
  priority: string;
  assignee: string;
  url: string;
  repository: string;
  latest_run: Run | null;
};

export type Repository = {
  id: number;
  full_name: string;
  default_branch: string;
  jira_project_key: string;
  review_status: string;
  config_yaml: string | null;
};

export type Integrations = {
  jira: { site_url: string; email: string; account: string } | null;
  github: { account: string } | null;
};

export type RunnerInfo = {
  id: number;
  name: string;
  online: boolean;
  last_seen_at: string | null;
};

export type AuthStatus = { setup_required: boolean; authenticated: boolean; paused: boolean };

export type LogEvent = { seq: number; type: string; payload: Record<string, unknown>; at: string };

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
  headers: Record<string, string> = {},
): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    method,
    headers: {
      "x-autopilot-csrf": "1",
      ...(body === undefined ? {} : { "content-type": "application/json" }),
      ...headers,
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const message = data?.detail ?? `The API is not reachable (${response.status})`;
    throw new ApiError(response.status, String(message));
  }
  return data as T;
}

/** Only follow links that are really web links: they come from other services. */
export function safeUrl(url: string | null | undefined): string | undefined {
  return url && /^https?:\/\//i.test(url) ? url : undefined;
}
