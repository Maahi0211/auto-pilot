"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ArrowUpRight, Check, CircleDot, ExternalLink, FolderGit2, GitPullRequest, Loader2, Lock, Plus, Search, Sparkles, Trash2, Wand2 } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";
import type { Issue, Run } from "@/lib/api";
import { Markdown } from "./Markdown";

const item = {
  initial: { opacity: 0, y: 12 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, scale: 0.96 },
};

type Source = Issue["source"];
type List = { issues: Issue[]; loading: boolean; error: string };

/**
 * Open issues with a GitHub / Jira switch. GitHub issues belong to the selected repository.
 * Jira tickets are not tied to a repository: "Work on it" asks where the work goes, an existing
 * repository or a new one.
 */
export function IssueList(props: {
  github: List;
  jira: List;
  jiraConnected: boolean;
  repos: RepoChoice[];
  selected: string;
  onWork: (ref: string, repo?: string) => void;
  onCreateRepo: (name: string, isPrivate: boolean) => Promise<string | null>;
  onConnectJira: () => void;
}) {
  const [source, setSource] = useState<Source>("github");
  const list = source === "jira" ? props.jira : props.github;
  const [choosing, setChoosing] = useState("");
  return (
    <section>
      <div className="mb-3 flex gap-1.5">
        {(["github", "jira"] as const).map((s) => {
          const l = s === "jira" ? props.jira : props.github;
          return (
            <button
              key={s}
              onClick={() => setSource(s)}
              className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium transition ${source === s ? "bg-ink text-canvas" : "text-muted hover:bg-black/5 dark:hover:bg-white/10"}`}
            >
              <span className={`size-1.5 rounded-full ${s === "jira" ? "bg-[#0052cc]" : "bg-good"}`} />
              {s === "jira" ? "Jira" : "GitHub"}
              {!l.loading && !(s === "jira" && !props.jiraConnected) && <span className="opacity-60">{l.issues.length}</span>}
            </button>
          );
        })}
      </div>
      {source === "jira" && !props.jiraConnected ? (
        <div className="glass flex items-center justify-between gap-3 rounded-2xl px-4 py-3 text-sm text-muted">
          Jira isn&apos;t connected yet.
          <button onClick={props.onConnectJira} className="rounded-full bg-[#0052cc] px-3 py-1.5 text-xs font-medium text-white">
            Connect Jira
          </button>
        </div>
      ) : source === "github" && !props.selected ? (
        <p className="px-1 text-sm text-muted">Choose a repository on the left to see its issues.</p>
      ) : (
        <>
          {list.loading && <Skeleton />}
          {list.error && <p className="glass rounded-2xl px-4 py-3 text-sm text-muted">{list.error}</p>}
          {!list.loading && !list.error && list.issues.length === 0 && (
            <p className="px-1 text-sm text-muted">No open {source === "jira" ? "Jira tickets" : "GitHub issues"}. Nice.</p>
          )}
        </>
      )}
      <div className="space-y-2">
        <AnimatePresence>
          {(source === "jira" && !props.jiraConnected) || list.loading
            ? null
            : list.issues.map((issue, index) => (
                <motion.div key={issue.ref} {...item} transition={{ delay: index * 0.03 }} className="glass group overflow-hidden rounded-2xl transition hover:shadow-[0_8px_30px_rgb(0_0_0/0.06)]">
                  <div className="flex items-center gap-3 px-4 py-3">
                    <CircleDot className={`size-4 shrink-0 ${issue.source === "jira" ? "text-[#0052cc]" : "text-good"}`} />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">{issue.title}</p>
                      <span className="flex items-center gap-2 text-xs text-muted">
                        <a href={issue.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-mono hover:text-accent">
                          {issue.ref} <ExternalLink className="size-3" />
                        </a>
                        {issue.source === "jira" && issue.repo && <span className="truncate">→ {issue.repo}</span>}
                      </span>
                    </div>
                    <motion.button
                      whileTap={{ scale: 0.95 }}
                      onClick={() => (issue.source === "jira" ? setChoosing((c) => (c === issue.ref ? "" : issue.ref)) : props.onWork(issue.ref))}
                      className="flex items-center gap-1.5 rounded-full bg-accent/10 px-3 py-1.5 text-xs font-medium text-accent opacity-80 transition hover:bg-accent hover:text-white group-hover:opacity-100"
                    >
                      <Wand2 className="size-3.5" /> Work on it
                    </motion.button>
                  </div>
                  <AnimatePresence initial={false}>
                    {choosing === issue.ref && (
                      <ChooseRepo
                        issue={issue}
                        repos={props.repos}
                        onCancel={() => setChoosing("")}
                        onCreateRepo={props.onCreateRepo}
                        onStart={(repo) => {
                          setChoosing("");
                          props.onWork(issue.ref, repo);
                        }}
                      />
                    )}
                  </AnimatePresence>
                </motion.div>
              ))}
        </AnimatePresence>
      </div>
    </section>
  );
}

const AUTO = "";
const NEW = "__new__";
export type RepoChoice = { name: string; description?: string; private?: boolean };

function slug(text: string) {
  return text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "new-project";
}

/**
 * Where a Jira ticket's work goes. Optional: "Let Claude decide" (the default when no repository is
 * linked) lets Claude pick one of your repositories or create a new one from the ticket.
 */
function ChooseRepo(props: {
  issue: Issue;
  repos: RepoChoice[];
  onCancel: () => void;
  onStart: (repo: string) => void;
  onCreateRepo: (name: string, isPrivate: boolean) => Promise<string | null>;
}) {
  const [target, setTarget] = useState(props.issue.repo || AUTO);
  const [query, setQuery] = useState("");
  const [name, setName] = useState(slug(props.issue.title));
  const [isPrivate, setPrivate] = useState(true);
  const [working, setWorking] = useState(false);
  const linked = props.issue.repo;
  const repos = [
    ...(linked ? [props.repos.find((r) => r.name === linked) ?? { name: linked }] : []),
    ...props.repos.filter((r) => r.name !== linked),
  ].filter((r) => r.name.toLowerCase().includes(query.toLowerCase()));

  async function start(event: FormEvent) {
    event.preventDefault();
    if (target !== NEW) return props.onStart(target);
    setWorking(true);
    const created = await props.onCreateRepo(name.trim(), isPrivate);
    setWorking(false);
    if (created) props.onStart(created);
  }

  const label = target === AUTO ? "Start" : target === NEW ? "Create repository and start" : `Start in ${target.split("/")[1]}`;
  return (
    <motion.form onSubmit={start} initial={{ height: 0 }} animate={{ height: "auto" }} exit={{ height: 0 }} className="overflow-hidden border-t border-line">
      <div className="space-y-2.5 px-4 py-3">
        <p className="text-xs font-medium text-muted">
          Where should this work go? <span className="font-normal">Optional</span>
        </p>
        <div className="overflow-hidden rounded-2xl border border-line bg-canvas/60">
          <Option
            selected={target === AUTO}
            onClick={() => setTarget(AUTO)}
            icon={<Sparkles className="size-4" />}
            title="Let Claude decide"
            detail="Picks one of your repositories from the ticket, or creates a new private one"
          />
          <Option selected={target === NEW} onClick={() => setTarget(NEW)} icon={<Plus className="size-4" />} title="New repository" detail="Create it on GitHub, then start there" />
          <div className="relative border-t border-line">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 size-3.5 -translate-y-1/2 text-muted" />
            <input
              className="w-full bg-transparent py-2.5 pl-9 pr-3 text-sm outline-none placeholder:text-muted"
              placeholder="Find a repository"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <div className="max-h-48 overflow-y-auto border-t border-line py-1">
            {repos.length === 0 && <p className="px-4 py-2 text-xs text-muted">No repository matches.</p>}
            {repos.map((r) => (
              <Option
                key={r.name}
                selected={target === r.name}
                onClick={() => setTarget(r.name)}
                icon={r.private ? <Lock className="size-3.5" /> : <FolderGit2 className="size-3.5" />}
                title={r.name.split("/")[1] ?? r.name}
                detail={[r.name.split("/")[0], r.description].filter(Boolean).join(" · ")}
                badge={r.name === linked ? "linked" : undefined}
                compact
              />
            ))}
          </div>
        </div>
        <AnimatePresence initial={false}>
          {target === NEW && (
            <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="flex items-center gap-2 overflow-hidden">
              <input className="field flex-1" value={name} onChange={(e) => setName(e.target.value)} placeholder="name or org/name" required />
              <button
                type="button"
                onClick={() => setPrivate((v) => !v)}
                className={`flex shrink-0 items-center gap-1.5 rounded-full px-3 py-2 text-xs font-medium transition ${isPrivate ? "bg-ink text-canvas" : "bg-black/5 text-muted dark:bg-white/10"}`}
              >
                <Lock className="size-3" /> {isPrivate ? "Private" : "Public"}
              </button>
            </motion.div>
          )}
        </AnimatePresence>
        <div className="flex justify-end gap-2 pt-1">
          <button type="button" onClick={props.onCancel} className="rounded-full px-3 py-1.5 text-xs font-medium text-muted hover:bg-black/5">
            Cancel
          </button>
          <button disabled={working} className="flex items-center gap-1.5 rounded-full bg-accent px-3.5 py-1.5 text-xs font-medium text-white disabled:opacity-60">
            {working && <Loader2 className="size-3.5 animate-spin" />}
            {label}
          </button>
        </div>
      </div>
    </motion.form>
  );
}

function Option(props: { selected: boolean; onClick: () => void; icon: ReactNode; title: string; detail?: string; badge?: string; compact?: boolean }) {
  return (
    <button
      type="button"
      onClick={props.onClick}
      className={`flex w-full items-center gap-3 px-3.5 text-left transition ${props.compact ? "py-1.5" : "py-2.5"} ${props.selected ? "bg-accent/10" : "hover:bg-black/[0.03] dark:hover:bg-white/5"}`}
    >
      <span className={`grid size-7 shrink-0 place-items-center rounded-lg ${props.selected ? "bg-accent text-white" : "bg-black/5 text-muted dark:bg-white/10"}`}>{props.icon}</span>
      <span className="min-w-0 flex-1">
        <span className={`flex items-center gap-1.5 text-sm font-medium ${props.selected ? "text-accent" : ""}`}>
          <span className="truncate">{props.title}</span>
          {props.badge && <span className="rounded-full bg-[#0052cc]/10 px-1.5 text-[10px] font-semibold uppercase text-[#0052cc]">{props.badge}</span>}
        </span>
        {props.detail && <span className="block truncate text-xs text-muted">{props.detail}</span>}
      </span>
      {props.selected && <Check className="size-4 shrink-0 text-accent" />}
    </button>
  );
}

type Tab = "issues" | "recent";

/** Segmented control between open issues and recent runs, with a sliding pill. */
export function Tabs({ tab, onChange, counts, action }: { tab: Tab; onChange: (t: Tab) => void; counts: Partial<Record<Tab, number>>; action?: ReactNode }) {
  const tabs: [Tab, string][] = [
    ["issues", "Open issues"],
    ["recent", "Recent"],
  ];
  return (
    <div className="mb-4 flex items-center justify-between">
      <div className="inline-flex rounded-full bg-black/[0.05] p-1 dark:bg-white/10">
        {tabs.map(([id, label]) => (
          <button key={id} onClick={() => onChange(id)} className="relative rounded-full px-4 py-1.5 text-sm font-medium">
            {tab === id && <motion.span layoutId="feed-tab" className="absolute inset-0 rounded-full bg-white shadow-sm dark:bg-white/15" transition={{ type: "spring", stiffness: 500, damping: 40 }} />}
            <span className={`relative ${tab === id ? "text-ink" : "text-muted"}`}>
              {label}
              {counts[id] !== undefined && <span className="ml-1.5 text-xs text-muted">{counts[id]}</span>}
            </span>
          </button>
        ))}
      </div>
      {action}
    </div>
  );
}

/** Removes finished runs from Recent, after a confirmation. Hidden when there are none. */
export function ClearButton({ runs, onClear }: { runs: Run[]; onClear: () => void }) {
  const finished = runs.filter((r) => r.status === "done" || r.status === "failed").length;
  if (!finished) return null;
  return (
    <button
      onClick={() => confirm(`Clear ${finished} finished run(s) from Recent?`) && onClear()}
      className="flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium text-muted transition hover:bg-bad/10 hover:text-bad"
    >
      <Trash2 className="size-3.5" /> Clear
    </button>
  );
}

/** Every recent run, newest first. */
export function RecentList({ runs }: { runs: Run[] }) {
  if (runs.length === 0) return <p className="px-1 text-sm text-muted">Nothing yet. Type a task or a question above.</p>;
  return (
    <section>
      <div className="space-y-2">
        <AnimatePresence initial={false}>
          {runs.map((run) => (
            <RunCard key={run.id} run={run} />
          ))}
        </AnimatePresence>
      </div>
    </section>
  );
}

const LABEL: Record<Run["kind"], string> = {
  issue: "Issue",
  task: "Task",
  question: "Question",
  review: "Review",
  autopilot: "Scheduled",
  merge: "Merge",
};

export function RunCard({ run }: { run: Run }) {
  const [open, setOpen] = useState(run.kind === "question"); // questions open to show the answer
  const answer = run.kind === "question" && run.status === "done" ? run.result : "";
  const target = run.kind === "review" || run.kind === "merge" ? `#${run.target}` : run.target;
  return (
    <motion.div layout {...item} className="glass overflow-hidden rounded-2xl">
      <button onClick={() => setOpen((v) => !v)} className="flex w-full items-center gap-3 px-4 py-3 text-left">
        <Status status={run.status} />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium">{target || "Pick doable issues"}</p>
          <p className="truncate text-xs text-muted">
            {LABEL[run.kind]} · {run.repo || "all repositories"} · {new Date(run.created_at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
          </p>
        </div>
        {run.pr_url && (
          <a href={run.pr_url} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()} className="flex items-center gap-1 rounded-full bg-good/10 px-2.5 py-1 text-xs font-medium text-good">
            <GitPullRequest className="size-3.5" /> PR <ArrowUpRight className="size-3" />
          </a>
        )}
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0 }} animate={{ height: "auto" }} exit={{ height: 0 }} className="overflow-hidden border-t border-line">
            {answer ? (
              <div className="max-h-[28rem] overflow-auto px-4 py-3">
                <Markdown text={answer} />
              </div>
            ) : (
              <pre className="max-h-72 overflow-auto whitespace-pre-wrap bg-black/[0.03] px-4 py-3 font-mono text-xs leading-relaxed text-muted">
                {run.log || "Waiting to start…"}
              </pre>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

function Status({ status }: { status: Run["status"] }) {
  if (status === "running" || status === "queued") return <Loader2 className="size-4 shrink-0 animate-spin text-accent" />;
  return <span className={`size-2.5 shrink-0 rounded-full ${status === "done" ? "bg-good" : "bg-bad"}`} />;
}

function Skeleton() {
  return (
    <div className="space-y-2">
      {[0, 1, 2].map((i) => (
        <motion.div key={i} animate={{ opacity: [0.4, 0.8, 0.4] }} transition={{ repeat: Infinity, duration: 1.4, delay: i * 0.15 }} className="glass h-14 rounded-2xl" />
      ))}
    </div>
  );
}
