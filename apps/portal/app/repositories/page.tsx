"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Button, Card, cell, ErrorNote, Field, inputClass, Table } from "@/components/ui";
import { api, type Integrations, type Repository } from "@/lib/api";

const EMPTY = { full_name: "", jira_project_key: "", default_branch: "", review_status: "In Review", config_yaml: "" };

export default function Repositories() {
  const queries = useQueryClient();
  const [form, setForm] = useState(EMPTY);
  const [notice, setNotice] = useState("");
  const repos = useQuery({ queryKey: ["repositories"], queryFn: () => api<Repository[]>("/repositories") });
  const integrations = useQuery({ queryKey: ["integrations"], queryFn: () => api<Integrations>("/integrations") });
  const available = useQuery({
    queryKey: ["github-repositories"],
    queryFn: () => api<string[]>("/integrations/github/repositories"),
    enabled: Boolean(integrations.data?.github),
  });
  const refresh = () => queries.invalidateQueries({ queryKey: ["repositories"] });

  const add = useMutation({
    mutationFn: () =>
      api<Repository & { has_config_file: boolean }>("/repositories", "POST", {
        ...form,
        default_branch: form.default_branch || null,
        config_yaml: form.config_yaml || null,
      }),
    onSuccess: (repo) => {
      setForm(EMPTY);
      setNotice(
        repo.has_config_file || repo.config_yaml
          ? `Added ${repo.full_name}.`
          : `Added ${repo.full_name}. It has no autopilot.yaml: commit one, or add the repository again with settings below.`,
      );
      refresh();
    },
  });
  const remove = useMutation({ mutationFn: (id: number) => api(`/repositories/${id}`, "DELETE"), onSuccess: refresh });

  const set = (key: keyof typeof EMPTY) => (event: { target: { value: string } }) =>
    setForm({ ...form, [key]: event.target.value });
  function onSubmit(event: FormEvent) {
    event.preventDefault();
    setNotice("");
    add.mutate();
  }

  return (
    <>
      <Card title="Repositories">
        <div className="space-y-3">
          <ErrorNote error={repos.error ?? remove.error} />
          <Table head={["Repository", "Base branch", "Jira project", "Status after PR", ""]} empty="No repositories yet.">
            {(repos.data ?? []).map((repo) => (
              <tr key={repo.id}>
                <td className={`${cell} font-mono`}>{repo.full_name}</td>
                <td className={cell}>{repo.default_branch}</td>
                <td className={cell}>{repo.jira_project_key}</td>
                <td className={cell}>{repo.review_status}</td>
                <td className={`${cell} text-right`}>
                  <Button variant="danger" onClick={() => confirm(`Remove ${repo.full_name}?`) && remove.mutate(repo.id)}>
                    Remove
                  </Button>
                </td>
              </tr>
            ))}
          </Table>
        </div>
      </Card>

      <Card title="Add a repository">
        {integrations.data && !integrations.data.github ? (
          <p className="text-sm text-muted">Connect GitHub in Settings first.</p>
        ) : (
          <form onSubmit={onSubmit} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="GitHub repository" hint="owner/name">
                <input className={inputClass} required list="github-repos" value={form.full_name} onChange={set("full_name")} />
                <datalist id="github-repos">
                  {(available.data ?? []).map((name) => (
                    <option key={name} value={name} />
                  ))}
                </datalist>
              </Field>
              <Field label="Jira project key" hint="The letters before the number, e.g. SHOP in SHOP-12">
                <input className={inputClass} required pattern="[A-Z][A-Z0-9_]+" value={form.jira_project_key} onChange={(e) => setForm({ ...form, jira_project_key: e.target.value.toUpperCase() })} />
              </Field>
              <Field label="Base branch" hint="Empty means the default branch">
                <input className={inputClass} value={form.default_branch} onChange={set("default_branch")} />
              </Field>
              <Field label="Jira status after the pull request" hint="Never a Done status">
                <input className={inputClass} required value={form.review_status} onChange={set("review_status")} />
              </Field>
            </div>
            <details>
              <summary className="cursor-pointer text-sm">Settings, if the repository has no autopilot.yaml</summary>
              <textarea className={`${inputClass} mt-2 font-mono`} rows={8} value={form.config_yaml} onChange={set("config_yaml")} placeholder={"version: 1\nproject: {name: my-app, repository: owner/name}\nvalidation:\n  image: python:3.13-slim\n  commands: [python -m unittest -q]"} />
            </details>
            {notice && <p className="text-sm text-muted">{notice}</p>}
            <ErrorNote error={add.error} />
            <Button type="submit" variant="primary" disabled={add.isPending}>
              Add repository
            </Button>
          </form>
        )}
      </Card>
    </>
  );
}
