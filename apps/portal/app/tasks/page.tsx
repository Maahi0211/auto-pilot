"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Badge, Button, Card, cell, ErrorNote, Table } from "@/components/ui";
import { api, type Run, safeUrl, type Task } from "@/lib/api";

export default function Tasks() {
  const router = useRouter();
  const queries = useQueryClient();
  const [planApproval, setPlanApproval] = useState(true);
  const tasks = useQuery({ queryKey: ["tasks"], queryFn: () => api<Task[]>("/tasks"), refetchInterval: 5000 });
  const sync = useMutation({
    mutationFn: () => api("/tasks/sync", "POST"),
    onSuccess: () => queries.invalidateQueries({ queryKey: ["tasks"] }),
  });
  const start = useMutation({
    mutationFn: (key: string) =>
      api<Run>("/runs", "POST", { task_key: key, require_plan_approval: planApproval }),
    onSuccess: (run) => router.push(`/runs/${run.id}`),
  });

  return (
    <Card
      title="Tasks"
      actions={
        <>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={planApproval} onChange={(e) => setPlanApproval(e.target.checked)} />
            Ask me to approve the plan
          </label>
          <Button onClick={() => sync.mutate()} disabled={sync.isPending}>
            {sync.isPending ? "Reading Jira…" : "Sync from Jira"}
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        <ErrorNote error={tasks.error ?? sync.error ?? start.error} />
        <Table
          head={["Issue", "Title", "State", "Jira", "Priority", ""]}
          empty="No tasks yet. Connect Jira in Settings, add a repository, then sync."
        >
          {(tasks.data ?? []).map((task) => (
            <tr key={task.key}>
              <td className={cell}>
                <a className="font-mono text-accent" href={safeUrl(task.url)} target="_blank" rel="noreferrer">
                  {task.key}
                </a>
              </td>
              <td className={cell}>
                {task.title}
                <div className="text-xs text-muted">{task.repository}</div>
              </td>
              <td className={cell}>
                <Badge value={task.state} />
              </td>
              <td className={cell}>{task.jira_status}</td>
              <td className={cell}>{task.priority}</td>
              <td className={`${cell} space-x-2 whitespace-nowrap text-right`}>
                {task.latest_run && (
                  <Link className="text-sm text-accent" href={`/runs/${task.latest_run.id}`}>
                    {task.latest_run.id}
                  </Link>
                )}
                {(task.state === "ready" || task.state === "blocked") && (
                  <Button variant="primary" disabled={start.isPending} onClick={() => start.mutate(task.key)}>
                    Run
                  </Button>
                )}
              </td>
            </tr>
          ))}
        </Table>
      </div>
    </Card>
  );
}
