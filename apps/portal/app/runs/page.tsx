"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Badge, Card, cell, ErrorNote, Table } from "@/components/ui";
import { api, type Run, safeUrl } from "@/lib/api";

export default function Runs() {
  const runs = useQuery({ queryKey: ["runs"], queryFn: () => api<Run[]>("/runs"), refetchInterval: 3000 });
  return (
    <Card title="Runs">
      <div className="space-y-3">
        <ErrorNote error={runs.error} />
        <Table head={["Run", "Issue", "Title", "Status", "Step", "Pull request"]} empty="No runs yet. Start one from Tasks.">
          {(runs.data ?? []).map((run) => (
            <tr key={run.id}>
              <td className={cell}>
                <Link className="font-mono text-accent" href={`/runs/${run.id}`}>
                  {run.id}
                </Link>
              </td>
              <td className={`${cell} font-mono`}>{run.task_key}</td>
              <td className={cell}>{run.title}</td>
              <td className={cell}>
                <Badge value={run.status} />
              </td>
              <td className={cell}>{run.step}</td>
              <td className={cell}>
                {run.pr_url && (
                  <a className="text-accent" href={safeUrl(run.pr_url)} target="_blank" rel="noreferrer">
                    open ({run.pr_state})
                  </a>
                )}
              </td>
            </tr>
          ))}
        </Table>
      </div>
    </Card>
  );
}
