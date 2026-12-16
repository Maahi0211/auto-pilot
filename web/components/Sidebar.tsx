"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Lock, PanelLeftClose, PanelLeftOpen, Pin, PinOff, Plane, Plus, RefreshCw, Search } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";
import { api, type GitHubRepo, type Repo } from "@/lib/api";

export const SIDEBAR = { open: 256, closed: 64 }; // px; the page and the dock follow these

type Props = {
  pinned: Repo[];
  github: GitHubRepo[];
  githubError: string;
  loading: boolean;
  selected: string;
  collapsed: boolean;
  onToggle: () => void;
  onSelect: (name: string) => void;
  onRefresh: () => void;
  onChange: () => void;
  onError: (message: string) => void;
};

/**
 * Repositories on the left. "Pinned" ones can be linked to a Jira project and are the ones the
 * schedule works on; "All repositories" is everything your GitHub token can see.
 */
export function Sidebar(props: Props) {
  const { pinned, github, collapsed, selected, onSelect } = props;
  const [query, setQuery] = useState("");
  const pinnedNames = new Set(pinned.map((r) => r.name));
  const others = github.filter((r) => !pinnedNames.has(r.name));
  const match = (name: string) => name.toLowerCase().includes(query.toLowerCase());
  const isPrivate = new Map(github.map((r) => [r.name, r.private]));

  async function pin(name: string, on: boolean) {
    try {
      await (on ? api("/repos", "POST", { name, jira_project: "" }) : api(`/repos/${name}`, "DELETE"));
      props.onChange();
    } catch (error) {
      props.onError((error as Error).message);
    }
  }

  return (
    <motion.aside
      initial={false}
      animate={{ width: collapsed ? SIDEBAR.closed : SIDEBAR.open }}
      transition={{ type: "spring", stiffness: 380, damping: 36 }}
      className="glass fixed inset-y-4 left-4 z-20 flex flex-col overflow-hidden rounded-3xl py-4 shadow-[0_8px_40px_rgb(0_0_0/0.06)]"
    >
      <div className={`mb-4 flex items-center ${collapsed ? "flex-col gap-3" : "justify-between px-4"}`}>
        <div className="flex items-center gap-2.5">
          <div className="grid size-8 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-[#0071e3] to-[#af52de] text-white shadow-md">
            <Plane className="size-4" />
          </div>
          {!collapsed && <span className="whitespace-nowrap text-[17px] font-semibold tracking-tight">Auto-Pilot</span>}
        </div>
        <IconButton label={collapsed ? "Expand sidebar" : "Collapse sidebar"} onClick={props.onToggle}>
          {collapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
        </IconButton>
      </div>

      {collapsed ? (
        <nav className="flex flex-1 flex-col items-center gap-1.5 overflow-y-auto px-2 pb-1">
          {pinned.map((r) => (
            <Tile key={r.name} name={r.name} active={selected === r.name} onClick={() => onSelect(r.name)} />
          ))}
          {pinned.length > 0 && others.length > 0 && <div className="my-1 h-px w-8 shrink-0 bg-line" />}
          {others.map((r) => (
            <Tile key={r.name} name={r.name} active={selected === r.name} onClick={() => onSelect(r.name)} />
          ))}
        </nav>
      ) : (
        <>
          <div className="relative mx-4 mb-3">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-3.5 -translate-y-1/2 text-muted" />
            <input className="field !py-2 !pl-8" placeholder="Find a repository" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>

          <nav className="flex-1 space-y-4 overflow-y-auto px-3">
            <Section title="Pinned" action={<AddForm onAdded={(name) => { onSelect(name); props.onChange(); }} onError={props.onError} />}>
              {pinned.length === 0 && <p className="px-3 py-1 text-xs text-muted">Pin a repository to link Jira and include it in the schedule.</p>}
              {pinned.filter((r) => match(r.name)).map((r) => (
                <Row key={r.name} name={r.name} detail={r.jira_project && `Jira ${r.jira_project}`} locked={isPrivate.get(r.name)} active={selected === r.name} onClick={() => onSelect(r.name)}>
                  <RowAction label="Unpin" onClick={() => pin(r.name, false)}>
                    <PinOff className="size-3.5" />
                  </RowAction>
                </Row>
              ))}
            </Section>

            <Section
              title="All repositories"
              action={
                <IconButton label="Reload repositories" onClick={props.onRefresh}>
                  <RefreshCw className={`size-3.5 ${props.loading ? "animate-spin" : ""}`} />
                </IconButton>
              }
            >
              {props.githubError && <p className="px-3 py-1 text-xs text-muted">{props.githubError}</p>}
              {props.loading && github.length === 0 && <p className="px-3 py-1 text-xs text-muted">Loading your repositories…</p>}
              {others.filter((r) => match(r.name)).map((r) => (
                <Row key={r.name} name={r.name} detail={r.description} locked={r.private} active={selected === r.name} onClick={() => onSelect(r.name)}>
                  <RowAction label="Pin" onClick={() => pin(r.name, true)}>
                    <Pin className="size-3.5" />
                  </RowAction>
                </Row>
              ))}
            </Section>
          </nav>
        </>
      )}
    </motion.aside>
  );
}

function Section({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <section className="relative">
      <div className="mb-1 flex items-center justify-between px-3">
        <span className="text-xs font-medium uppercase tracking-wider text-muted">{title}</span>
        {action}
      </div>
      <div className="space-y-0.5">{children}</div>
    </section>
  );
}

function Row(props: { name: string; detail?: string; locked?: boolean; active: boolean; onClick: () => void; children: ReactNode }) {
  const [owner, name] = props.name.split("/");
  return (
    <div role="button" tabIndex={0} onClick={props.onClick} onKeyDown={(e) => e.key === "Enter" && props.onClick()} className="group relative flex w-full cursor-pointer items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm">
      {props.active && <motion.div layoutId="repo-pill" className="absolute inset-0 rounded-xl bg-accent/10" transition={{ type: "spring", stiffness: 500, damping: 40 }} />}
      <span className="relative min-w-0 flex-1">
        <span className="flex items-center gap-1.5">
          <span className={`truncate font-medium ${props.active ? "text-accent" : ""}`}>{name}</span>
          {props.locked && <Lock className="size-3 shrink-0 text-muted" />}
        </span>
        <span className="block truncate text-xs text-muted">{props.detail ? `${owner} · ${props.detail}` : owner}</span>
      </span>
      <span className="relative opacity-0 transition group-hover:opacity-100">{props.children}</span>
    </div>
  );
}

function RowAction({ label, onClick, children }: { label: string; onClick: () => void; children: ReactNode }) {
  return (
    <button
      aria-label={label}
      title={label}
      onClick={(e) => {
        e.stopPropagation();
        onClick();
      }}
      className="grid size-6 place-items-center rounded-full text-muted hover:bg-black/5 hover:text-ink"
    >
      {children}
    </button>
  );
}

function Tile({ name, active, onClick }: { name: string; active: boolean; onClick: () => void }) {
  const short = name.split("/")[1] ?? name;
  return (
    <motion.button
      whileTap={{ scale: 0.92 }}
      title={name}
      aria-label={name}
      onClick={onClick}
      className={`grid size-10 shrink-0 place-items-center rounded-xl text-[13px] font-semibold uppercase transition-colors ${active ? "bg-accent text-white" : "bg-black/5 text-ink hover:bg-black/10 dark:bg-white/10"}`}
    >
      {short.replace(/[^a-z0-9]/gi, "").slice(0, 2) || "?"}
    </motion.button>
  );
}

function IconButton({ label, onClick, children }: { label: string; onClick: () => void; children: ReactNode }) {
  return (
    <button aria-label={label} title={label} onClick={onClick} className="grid size-7 place-items-center rounded-full text-muted transition hover:bg-black/5 hover:text-ink">
      {children}
    </button>
  );
}

/** Pin a repository by name, with an optional Jira project, e.g. one the token can't list. */
function AddForm({ onAdded, onError }: { onAdded: (name: string) => void; onError: (m: string) => void }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [jira, setJira] = useState("");

  async function add(event: FormEvent) {
    event.preventDefault();
    try {
      await api("/repos", "POST", { name: name.trim(), jira_project: jira.trim() });
      onAdded(name.trim());
      setName("");
      setJira("");
      setOpen(false);
    } catch (error) {
      onError((error as Error).message);
    }
  }

  return (
    <>
      <IconButton label="Pin a repository with Jira" onClick={() => setOpen((v) => !v)}>
        <motion.span animate={{ rotate: open ? 45 : 0 }}>
          <Plus className="size-4" />
        </motion.span>
      </IconButton>
      <AnimatePresence initial={false}>
        {open && (
          <motion.form
            onSubmit={add}
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="absolute left-3 right-3 z-10 mt-8 space-y-2 overflow-hidden rounded-2xl bg-canvas p-2 shadow-lg"
          >
            <input className="field" autoFocus placeholder="owner/name" value={name} onChange={(e) => setName(e.target.value)} required />
            <input className="field" placeholder="Jira project (optional)" value={jira} onChange={(e) => setJira(e.target.value.toUpperCase())} />
            <button className="w-full rounded-xl bg-accent py-2 text-sm font-medium text-white transition hover:brightness-110">Pin</button>
          </motion.form>
        )}
      </AnimatePresence>
    </>
  );
}
