"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Badge, Button, Card, cell, ErrorNote, Field, inputClass, Table } from "@/components/ui";
import { api, type Integrations, type RunnerInfo } from "@/lib/api";

export default function Settings() {
  const queries = useQueryClient();
  const integrations = useQuery({ queryKey: ["integrations"], queryFn: () => api<Integrations>("/integrations") });
  const runners = useQuery({ queryKey: ["runners"], queryFn: () => api<RunnerInfo[]>("/runners"), refetchInterval: 5000 });
  const disconnect = useMutation({
    mutationFn: (kind: string) => api(`/integrations/${kind}`, "DELETE"),
    onSuccess: () => queries.invalidateQueries({ queryKey: ["integrations"] }),
  });
  const revoke = useMutation({
    mutationFn: (id: number) => api(`/runners/${id}`, "DELETE"),
    onSuccess: () => queries.invalidateQueries({ queryKey: ["runners"] }),
  });
  const pause = useMutation({
    mutationFn: () => api("/control", "PUT", { paused: true }),
    onSuccess: () => queries.invalidateQueries({ queryKey: ["auth"] }),
  });
  const jira = integrations.data?.jira;
  const github = integrations.data?.github;

  return (
    <>
      <ErrorNote error={integrations.error ?? disconnect.error ?? revoke.error} />
      <Card title="Jira" actions={jira && <Button variant="danger" onClick={() => disconnect.mutate("jira")}>Disconnect</Button>}>
        {jira && (
          <p className="mb-3 text-sm">
            Connected to <strong>{jira.site_url}</strong> as {jira.account}.
          </p>
        )}
        <JiraForm />
      </Card>
      <Card title="GitHub" actions={github && <Button variant="danger" onClick={() => disconnect.mutate("github")}>Disconnect</Button>}>
        {github && (
          <p className="mb-3 text-sm">
            Connected as <strong>{github.account}</strong>.
          </p>
        )}
        <GitHubForm />
      </Card>
      <Card title="Runners" actions={<Button onClick={() => pause.mutate()}>Pause all work</Button>}>
        <Table head={["Name", "State", "Last seen", ""]} empty="No runner yet. In a terminal: ap login, then ap runner start">
          {(runners.data ?? []).map((runner) => (
            <tr key={runner.id}>
              <td className={cell}>{runner.name}</td>
              <td className={cell}>
                <Badge value={runner.online ? "running" : "offline"} />
              </td>
              <td className={cell}>{runner.last_seen_at ? new Date(runner.last_seen_at).toLocaleString() : "never"}</td>
              <td className={`${cell} text-right`}>
                <Button variant="danger" onClick={() => confirm(`Revoke ${runner.name}?`) && revoke.mutate(runner.id)}>
                  Revoke
                </Button>
              </td>
            </tr>
          ))}
        </Table>
      </Card>
    </>
  );
}

function useConnect(kind: "jira" | "github", done: () => void) {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: (body: unknown) => api(`/integrations/${kind}`, "PUT", body),
    onSuccess: () => {
      done(); // forget the token as soon as the server has it
      queries.invalidateQueries({ queryKey: ["integrations"] });
    },
  });
}

function JiraForm() {
  const [site, setSite] = useState("");
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const connect = useConnect("jira", () => setToken(""));
  function onSubmit(event: FormEvent) {
    event.preventDefault();
    connect.mutate({ site_url: site, email, api_token: token });
  }
  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="Site address">
          <input className={inputClass} required placeholder="https://you.atlassian.net" value={site} onChange={(e) => setSite(e.target.value)} />
        </Field>
        <Field label="Account email">
          <input className={inputClass} required type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="API token">
          <input className={inputClass} required type="password" autoComplete="off" value={token} onChange={(e) => setToken(e.target.value)} />
        </Field>
      </div>
      <p className="text-xs text-muted">
        Create a token at{" "}
        <a className="text-accent" href="https://id.atlassian.com/manage-profile/security/api-tokens" target="_blank" rel="noreferrer">
          id.atlassian.com → Security → API tokens
        </a>
        . Use “Create API token”, not the “with scopes” kind. It is stored encrypted on this machine.
      </p>
      <ErrorNote error={connect.error} />
      <Button type="submit" variant="primary" disabled={connect.isPending}>
        {connect.isPending ? "Checking…" : "Connect Jira"}
      </Button>
    </form>
  );
}

function GitHubForm() {
  const [token, setToken] = useState("");
  const connect = useConnect("github", () => setToken(""));
  function onSubmit(event: FormEvent) {
    event.preventDefault();
    connect.mutate({ token });
  }
  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <Field label="Fine-grained personal access token">
        <input className={`${inputClass} sm:max-w-md`} required type="password" autoComplete="off" value={token} onChange={(e) => setToken(e.target.value)} />
      </Field>
      <p className="text-xs text-muted">
        Create one at{" "}
        <a className="text-accent" href="https://github.com/settings/personal-access-tokens" target="_blank" rel="noreferrer">
          github.com → Settings → Fine-grained tokens
        </a>
        : choose only the repositories you want, with Contents and Pull requests set to read and write. It is stored encrypted on this machine.
      </p>
      <ErrorNote error={connect.error} />
      <Button type="submit" variant="primary" disabled={connect.isPending}>
        {connect.isPending ? "Checking…" : "Connect GitHub"}
      </Button>
    </form>
  );
}
