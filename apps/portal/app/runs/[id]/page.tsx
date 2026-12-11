"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Badge, Button, Card, Code, ErrorNote, inputClass } from "@/components/ui";
import { api, type LogEvent, type Run, type RunDetail, type RunnerInfo, safeUrl } from "@/lib/api";

const FINISHED = ["pr_created", "needs_clarification", "failed", "rejected", "cancelled"];
const STEPS = ["baseline", "analyse", "plan", "implement", "validate", "review", "policy", "publish"];

function useLog(id: string) {
  const [events, setEvents] = useState<LogEvent[]>([]);
  useEffect(() => {
    setEvents([]);
    const source = new EventSource(`/api/v1/runs/${id}/stream`);
    source.addEventListener("log", (message) => {
      const event = JSON.parse((message as MessageEvent).data) as LogEvent;
      // A reconnect can repeat events.
      setEvents((all) => (all.some((e) => e.seq === event.seq) ? all : [...all, event]));
    });
    source.addEventListener("end", () => source.close());
    return () => source.close();
  }, [id]);
  return events;
}

function line(event: LogEvent): string | null {
  const p = event.payload;
  switch (event.type) {
    case "step":
      return `▸ ${p.node}`;
    case "agent.text":
      return `  ${p.text}`;
    case "agent.tool_use":
      return `  [${Object.values(p).join(" ")}]`;
    case "validation":
      return p.passed ? "  checks passed" : "  checks failed";
    case "review":
      return `  review: ${(p.findings as unknown[]).length} finding(s)`;
    case "pull_request":
      return `  draft pull request: ${p.url}`;
    case "outcome":
      return `● ${String(p.outcome).replaceAll("_", " ")} ${p.detail ?? ""}`;
    default:
      return null;
  }
}

type Finding = { severity: string; file: string; line?: number | null; explanation: string; suggested_fix: string };
type Report = { passed: boolean; commands: { command: string; passed: boolean; output: string }[] };

function parsed<T>(artifacts: Record<string, string>, prefix: string): T | null {
  const names = Object.keys(artifacts).filter((n) => n.startsWith(prefix)).sort();
  const latest = names.at(-1);
  if (!latest) return null;
  try {
    return JSON.parse(artifacts[latest]) as T;
  } catch {
    return null; // cut off because it was very large
  }
}

export default function RunPage() {
  const id = String(useParams().id).toUpperCase();
  const router = useRouter();
  const queries = useQueryClient();
  const [comment, setComment] = useState("");
  const events = useLog(id);
  const log = useRef<HTMLDivElement>(null);

  const run = useQuery({
    queryKey: ["run", id],
    queryFn: () => api<RunDetail>(`/runs/${id}`),
    refetchInterval: (query) => (FINISHED.includes(query.state.data?.status ?? "") ? 10_000 : 1500),
  });
  const runners = useQuery({ queryKey: ["runners"], queryFn: () => api<RunnerInfo[]>("/runners"), refetchInterval: 5000 });
  const refresh = () => queries.invalidateQueries({ queryKey: ["run", id] });

  const answer = useMutation({
    mutationFn: (action: "approve" | "reject" | "revise") =>
      api(`/runs/${id}/${action}`, "POST", { content_hash: run.data?.approval?.hash, comment }),
    onSuccess: () => setComment(""),
    onSettled: refresh,
  });
  const cancel = useMutation({ mutationFn: () => api(`/runs/${id}/cancel`, "POST"), onSettled: refresh });
  const retry = useMutation({
    mutationFn: () => api<Run>(`/runs/${id}/retry`, "POST"),
    onSuccess: (next) => router.push(`/runs/${next.id}`),
  });

  useEffect(() => {
    const element = log.current?.querySelector("pre");
    if (element) element.scrollTop = element.scrollHeight;
  }, [events]);

  if (run.isPending) return <p className="text-sm text-muted">Loading…</p>;
  if (run.isError) return <ErrorNote error={run.error} />;
  const data = run.data;
  const finished = FINISHED.includes(data.status);
  const findings = parsed<Finding[]>(data.artifacts, "review-");
  const validation = parsed<Report>(data.artifacts, "validation-");
  const patch = data.artifacts["change.patch"];
  const offline = data.status === "queued" && runners.data && !runners.data.some((r) => r.online);

  return (
    <>
      <Card
        title={
          <span className="flex flex-wrap items-center gap-2">
            {data.id} · {data.task_key} <Badge value={data.status} />
          </span>
        }
        actions={
          <>
            {!finished && (
              <Button variant="danger" onClick={() => cancel.mutate()} disabled={data.cancel_requested}>
                {data.cancel_requested ? "Cancelling…" : "Cancel run"}
              </Button>
            )}
            {finished && data.status !== "pr_created" && <Button onClick={() => retry.mutate()}>Retry</Button>}
            {data.pr_url && (
              <a className="rounded-md bg-accent px-3 py-1.5 text-sm font-medium text-white dark:text-black" href={safeUrl(data.pr_url)} target="_blank" rel="noreferrer">
                Open draft pull request
              </a>
            )}
          </>
        }
      >
        <div className="space-y-3">
          <p>{data.title}</p>
          <p className="text-sm text-muted">
            {data.repository}
            {data.retry_of && (
              <>
                {" · retry of "}
                <Link className="text-accent" href={`/runs/${data.retry_of}`}>
                  {data.retry_of}
                </Link>
              </>
            )}
          </p>
          <ol className="flex flex-wrap gap-1 text-xs">
            {STEPS.map((step) => (
              <li key={step} className={`rounded border px-2 py-0.5 ${data.step === step || (data.step === "repair" && step === "implement") ? "border-accent font-semibold text-accent" : "border-line text-muted"}`}>
                {step}
              </li>
            ))}
          </ol>
          {offline && <ErrorNote error="No runner is online. Start one in a terminal: ap runner start" />}
          {data.detail && <Code>{data.detail}</Code>}
          {data.jira_updates.map((update) => (
            <p key={update.kind} className="text-sm text-muted">
              {update.kind === "jira_comment" ? "Jira comment" : "Jira status change"}:{" "}
              {update.sent ? "sent" : update.error || "pending"}
            </p>
          ))}
          <ErrorNote error={cancel.error ?? retry.error} />
        </div>
      </Card>

      {data.approval && (
        <Card title={data.approval.kind === "plan" ? "Approve the plan?" : "This change needs your approval"}>
          <div className="space-y-3">
            <Code>{data.approval.content}</Code>
            {data.approval.kind === "diff" && patch && <Diff patch={patch} />}
            <textarea className={inputClass} rows={2} placeholder="Comment (required to ask for changes)" value={comment} onChange={(e) => setComment(e.target.value)} />
            <ErrorNote error={answer.error} />
            <div className="flex flex-wrap gap-2">
              <Button variant="primary" disabled={answer.isPending} onClick={() => answer.mutate("approve")}>
                Approve
              </Button>
              <Button disabled={answer.isPending || !comment.trim()} onClick={() => answer.mutate("revise")}>
                Ask for changes
              </Button>
              <Button variant="danger" disabled={answer.isPending} onClick={() => answer.mutate("reject")}>
                Reject
              </Button>
            </div>
          </div>
        </Card>
      )}

      <Card title="Log">
        <div ref={log}>
          <Code className="h-80">{events.map(line).filter(Boolean).join("\n") || "Nothing yet."}</Code>
        </div>
      </Card>

      {validation && (
        <Card title={`Checks: ${validation.passed ? "passed" : "failed"}`}>
          {validation.commands.map((command) => (
            <details key={command.command} open={!command.passed} className="text-sm">
              <summary className="cursor-pointer font-mono">
                {command.passed ? "✓" : "✗"} {command.command}
              </summary>
              <Code>{command.output}</Code>
            </details>
          ))}
        </Card>
      )}

      {findings && (
        <Card title="Automated review">
          {findings.length === 0 ? (
            <p className="text-sm text-muted">No findings. This does not replace your own review.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {findings.map((finding, index) => (
                <li key={index}>
                  <Badge value={finding.severity} /> <span className="font-mono">{finding.file}{finding.line ? `:${finding.line}` : ""}</span> {finding.explanation} {finding.suggested_fix}
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      {patch && data.approval?.kind !== "diff" && (
        <Card title="Change">
          <Diff patch={patch} />
        </Card>
      )}

      {data.artifacts["plan.md"] && data.approval?.kind !== "plan" && (
        <Card title="Plan">
          <Code>{data.artifacts["plan.md"]}</Code>
        </Card>
      )}
    </>
  );
}

function Diff({ patch }: { patch: string }) {
  const tone = (text: string) =>
    text.startsWith("+") && !text.startsWith("+++")
      ? "bg-green-500/15"
      : text.startsWith("-") && !text.startsWith("---")
        ? "bg-red-500/15"
        : text.startsWith("@@")
          ? "text-accent"
          : "";
  return (
    <pre className="max-h-[32rem] overflow-auto rounded-md border border-line bg-bg p-3 font-mono text-xs">
      {patch.split("\n").map((text, index) => (
        <div key={index} className={tone(text)}>
          {text || " "}
        </div>
      ))}
    </pre>
  );
}
