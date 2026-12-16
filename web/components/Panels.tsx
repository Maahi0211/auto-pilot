"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Check, ExternalLink, GitMerge, Play, ScanSearch, X } from "lucide-react";
import { type InputHTMLAttributes, type ReactNode, useEffect, useState } from "react";
import { api, type Pull, type Run, type Settings } from "@/lib/api";
import { RunCard } from "./Feed";

/** A sheet that slides in from the right, over a dimmed backdrop. */
export function Sheet({ title, open, onClose, children }: { title: string; open: boolean; onClose: () => void; children: ReactNode }) {
  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose} className="fixed inset-0 z-40 bg-black/20 backdrop-blur-[2px]" />
          <motion.aside
            initial={{ x: "105%" }}
            animate={{ x: 0 }}
            exit={{ x: "105%" }}
            transition={{ type: "spring", stiffness: 320, damping: 34 }}
            className="glass-strong fixed inset-y-4 right-4 z-50 flex w-[min(440px,calc(100vw-2rem))] flex-col rounded-3xl shadow-[0_20px_80px_rgb(0_0_0/0.2)]"
          >
            <header className="flex items-center justify-between px-6 pb-2 pt-5">
              <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
              <button onClick={onClose} aria-label="Close" className="grid size-8 place-items-center rounded-full bg-black/5 text-muted hover:text-ink">
                <X className="size-4" />
              </button>
            </header>
            <div className="flex-1 overflow-y-auto px-6 pb-6 pt-2">{children}</div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}

export function PullsPanel({ repo, onStarted, onError }: { repo: string; onStarted: () => void; onError: (m: string) => void }) {
  const [pulls, setPulls] = useState<Pull[] | null>(null);
  useEffect(() => {
    if (!repo) return;
    setPulls(null);
    api<Pull[]>(`/repos/${repo}/pulls`).then(setPulls, (e) => {
      setPulls([]);
      onError(e.message);
    });
  }, [repo, onError]);

  async function act(kind: "reviews" | "merges", pull: Pull) {
    if (kind === "merges" && !confirm(`Merge #${pull.number} "${pull.title}" into ${repo}?`)) return;
    try {
      await api(`/${kind}`, "POST", { repo, number: pull.number });
      onStarted();
    } catch (e) {
      onError((e as Error).message);
    }
  }

  if (!repo) return <p className="text-sm text-muted">Choose a repository first.</p>;
  if (!pulls) return <p className="text-sm text-muted">Loading pull requests…</p>;
  if (pulls.length === 0) return <p className="text-sm text-muted">No open pull requests.</p>;
  return (
    <div className="space-y-2">
      {pulls.map((pull) => (
        <div key={pull.number} className="rounded-2xl border border-line p-4">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="text-sm font-medium">{pull.title}</p>
              <a href={pull.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-mono text-xs text-muted hover:text-accent">
                #{pull.number} {pull.branch} <ExternalLink className="size-3" />
              </a>
            </div>
            {pull.by_autopilot && <span className="shrink-0 rounded-full bg-accent/10 px-2 py-0.5 text-[11px] font-medium text-accent">Auto-Pilot</span>}
          </div>
          <div className="mt-3 flex gap-2">
            <button onClick={() => act("reviews", pull)} className="flex items-center gap-1.5 rounded-full bg-black/5 px-3 py-1.5 text-xs font-medium hover:bg-black/10">
              <ScanSearch className="size-3.5" /> Review
            </button>
            <button onClick={() => act("merges", pull)} className="flex items-center gap-1.5 rounded-full bg-good/10 px-3 py-1.5 text-xs font-medium text-good hover:bg-good hover:text-white">
              <GitMerge className="size-3.5" /> Approve &amp; merge
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}

export function ActivityPanel({ runs }: { runs: Run[] }) {
  if (runs.length === 0) return <p className="text-sm text-muted">Nothing has run yet.</p>;
  return (
    <div className="space-y-2">
      {runs.map((run) => (
        <RunCard key={run.id} run={run} />
      ))}
    </div>
  );
}

const PRESETS = [
  ["Weekdays 9:00", "0 9 * * 1-5"],
  ["Every day 2:00", "0 2 * * *"],
  ["Every 6 hours", "0 */6 * * *"],
];

export function SchedulePanel({ settings, onSave, onRunNow }: { settings: Settings; onSave: (c: Partial<Settings>) => Promise<void>; onRunNow: () => void }) {
  const [cron, setCron] = useState(settings.schedule_cron);
  const [max, setMax] = useState(settings.schedule_max_issues);
  return (
    <div className="space-y-5">
      <p className="text-sm text-muted">At the scheduled time Auto-Pilot reads every repository&apos;s open issues, picks the clear and small ones, and opens a pull request for each. Nothing merges until you approve it.</p>
      <Row label="Run on a schedule">
        <Toggle on={settings.schedule_enabled} onChange={(on) => onSave({ schedule_enabled: on })} />
      </Row>
      <div className="space-y-2">
        <label className="text-sm font-medium">When (cron)</label>
        <div className="flex gap-2">
          <input className="field font-mono" value={cron} onChange={(e) => setCron(e.target.value)} />
          <button onClick={() => onSave({ schedule_cron: cron })} className="rounded-xl bg-accent px-4 text-sm font-medium text-white">
            Save
          </button>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {PRESETS.map(([label, value]) => (
            <button key={value} onClick={() => setCron(value)} className={`rounded-full px-3 py-1 text-xs ${cron === value ? "bg-accent text-white" : "bg-black/5 hover:bg-black/10"}`}>
              {label}
            </button>
          ))}
        </div>
      </div>
      <Row label="Issues per run">
        <input type="number" min={1} max={10} className="field w-20 text-center" value={max} onChange={(e) => setMax(Number(e.target.value))} onBlur={() => onSave({ schedule_max_issues: max })} />
      </Row>
      <div className="rounded-2xl bg-black/[0.03] p-4 text-sm">
        <span className="text-muted">Next run: </span>
        <span className="font-medium">{settings.schedule_enabled && settings.next_run ? new Date(settings.next_run).toLocaleString() : "not scheduled"}</span>
      </div>
      <button onClick={onRunNow} className="flex w-full items-center justify-center gap-2 rounded-2xl bg-ink py-3 text-sm font-medium text-canvas transition hover:opacity-90">
        <Play className="size-4" /> Run now
      </button>
    </div>
  );
}

export function SettingsPanel({
  settings,
  onSave,
  onSettings,
}: {
  settings: Settings;
  onSave: (c: Partial<Settings>) => Promise<void>;
  onSettings: (s: Settings) => void;
}) {
  const [form, setForm] = useState(settings);
  const [saved, setSaved] = useState(false);
  const set = (key: keyof Settings) => (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value });

  async function save() {
    await onSave(form);
    setSaved(true);
    setTimeout(() => setSaved(false), 1600);
  }

  return (
    <div className="space-y-6">
      <Group title="Claude">
        <div className="grid grid-cols-2 rounded-xl bg-black/5 p-1">
          {(["claude_code", "api"] as const).map((mode) => (
            <button key={mode} onClick={() => setForm({ ...form, mode })} className="relative rounded-lg py-2 text-sm font-medium">
              {form.mode === mode && <motion.span layoutId="mode" className="absolute inset-0 rounded-lg bg-white shadow-sm dark:bg-white/15" />}
              <span className="relative">{mode === "claude_code" ? "Claude Code" : "API key"}</span>
            </button>
          ))}
        </div>
        <p className="text-xs text-muted">
          {form.mode === "claude_code"
            ? "Uses the claude command on this computer and your Claude Code sign-in."
            : "Calls the Claude API with your key. Billed to your Anthropic account."}
        </p>
        {form.mode === "api" && (
          <>
            <Input label="Anthropic API key" type="password" value={form.anthropic_api_key} onChange={set("anthropic_api_key")} />
            <Input label="Model" value={form.model} onChange={set("model")} />
          </>
        )}
      </Group>
      <Group title="GitHub">
        <Input label="Token (Contents, Issues, Pull requests: read & write)" type="password" value={form.github_token} onChange={set("github_token")} />
      </Group>
      <Group title="Jira (optional)">
        <JiraConnect settings={settings} onSettings={onSettings} />
        <Input label="Tickets to show (JQL)" placeholder="statusCategory != Done ORDER BY updated DESC" value={form.jira_jql} onChange={set("jira_jql")} />
      </Group>
      <motion.button whileTap={{ scale: 0.98 }} onClick={save} className="flex w-full items-center justify-center gap-2 rounded-2xl bg-accent py-3 text-sm font-medium text-white">
        {saved ? (
          <>
            <Check className="size-4" /> Saved
          </>
        ) : (
          "Save"
        )}
      </motion.button>
    </div>
  );
}

/**
 * Sign in to Atlassian's MCP server (OAuth). Opens Atlassian's page in a new tab, then waits for
 * the backend to report the connection (the tab comes back to /api/jira/callback).
 */
function JiraConnect({ settings, onSettings }: { settings: Settings; onSettings: (s: Settings) => void }) {
  const [state, setState] = useState<"idle" | "waiting" | "error">("idle");
  const [error, setError] = useState("");

  async function connect() {
    const tab = window.open("", "_blank"); // opened now, while it is still a click, so it isn't blocked
    setState("waiting");
    setError("");
    try {
      const { url } = await api<{ url: string }>("/jira/connect", "POST");
      if (url && tab) tab.location.href = url;
      else tab?.close();
      for (let i = 0; i < 150; i++) {
        const fresh = await api<Settings>("/settings");
        if (fresh.jira_connected) {
          onSettings(fresh);
          setState("idle");
          return;
        }
        await new Promise((r) => setTimeout(r, 2000));
      }
      throw new Error("Timed out waiting for the Atlassian sign-in.");
    } catch (e) {
      tab?.close();
      setError((e as Error).message);
      setState("error");
    }
  }

  async function disconnect() {
    if (!confirm("Disconnect Jira? You can connect again at any time.")) return;
    await api("/jira/connect", "DELETE");
    onSettings(await api<Settings>("/settings"));
  }

  if (settings.jira_connected)
    return (
      <div className="flex items-center justify-between rounded-xl bg-good/10 px-3 py-2.5 text-sm">
        <span className="flex items-center gap-2 text-good">
          <Check className="size-4" /> Connected{settings.jira_site ? ` to ${settings.jira_site.replace(/^https?:\/\//, "")}` : ""}
        </span>
        <button onClick={disconnect} className="text-xs font-medium text-muted hover:text-bad">
          Disconnect
        </button>
      </div>
    );
  return (
    <div className="space-y-2">
      <button
        onClick={connect}
        disabled={state === "waiting"}
        className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#0052cc] py-2.5 text-sm font-medium text-white transition hover:brightness-110 disabled:opacity-70"
      >
        {state === "waiting" ? "Waiting for Atlassian sign-in…" : "Connect Jira"}
      </button>
      <p className="text-xs text-muted">
        {error || "Signs in with Atlassian in your browser, through Atlassian's official MCP server. No API token needed."}
      </p>
    </div>
  );
}

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-2.5">
      <h3 className="text-xs font-medium uppercase tracking-wider text-muted">{title}</h3>
      {children}
    </section>
  );
}

function Input({ label, ...props }: { label: string } & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="block space-y-1">
      <span className="text-xs text-muted">{label}</span>
      <input className="field" autoComplete="off" {...props} />
    </label>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-sm font-medium">{label}</span>
      {children}
    </div>
  );
}

function Toggle({ on, onChange }: { on: boolean; onChange: (on: boolean) => void }) {
  return (
    <button onClick={() => onChange(!on)} aria-pressed={on} className={`flex h-7 w-12 items-center rounded-full p-0.5 transition-colors ${on ? "bg-good" : "bg-black/15"}`}>
      <motion.span layout transition={{ type: "spring", stiffness: 600, damping: 35 }} className={`size-6 rounded-full bg-white shadow ${on ? "ml-auto" : ""}`} />
    </button>
  );
}
