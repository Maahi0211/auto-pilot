"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Activity, CalendarClock, GitPullRequest, Settings2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { CommandBar } from "@/components/CommandBar";
import { Dock, type Tool } from "@/components/Dock";
import { ClearButton, IssueList, RecentList, Tabs } from "@/components/Feed";
import { ActivityPanel, PullsPanel, SchedulePanel, Sheet, SettingsPanel } from "@/components/Panels";
import { SIDEBAR, Sidebar } from "@/components/Sidebar";
import { api, type GitHubRepo, type Issue, type Repo, type Run, type Settings } from "@/lib/api";

const REVIEW = /^review\s+#?(\d+)$/i;
const GAP = 16; // px between the window edge, the sidebar and the main area

export default function Home() {
  const [repos, setRepos] = useState<Repo[]>([]);
  const [github, setGithub] = useState<GitHubRepo[]>([]);
  const [githubState, setGithubState] = useState({ loading: true, error: "" });
  const [collapsed, setCollapsed] = useState(false);
  const [selected, setSelected] = useState("");
  const [issues, setIssues] = useState<Issue[]>([]);
  const [issueState, setIssueState] = useState({ loading: false, error: "" });
  const [jira, setJira] = useState({ issues: [] as Issue[], loading: false, error: "" });
  const [runs, setRuns] = useState<Run[]>([]);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [panel, setPanel] = useState("");
  const [tab, setTab] = useState<"issues" | "recent">("issues");
  const [toast, setToast] = useState("");
  const [busy, setBusy] = useState(false);

  const notify = useCallback((message: string) => {
    setToast(message);
    setTimeout(() => setToast(""), 4000);
  }, []);

  const loadRepos = useCallback(async () => {
    const list = await api<Repo[]>("/repos");
    setRepos(list);
    setSelected((current) => current || list[0]?.name || "");
  }, []);
  // Every repository the GitHub token can see, so you can pick one without typing its name.
  const loadGithub = useCallback(async (refresh = false) => {
    setGithubState({ loading: true, error: "" });
    try {
      const list = await api<GitHubRepo[]>(`/github/repos${refresh ? "?refresh=true" : ""}`);
      setGithub(list);
      setGithubState({ loading: false, error: "" });
      setSelected((current) => current || list[0]?.name || "");
    } catch (e) {
      setGithubState({ loading: false, error: (e as Error).message });
    }
  }, []);

  useEffect(() => setCollapsed(localStorage.getItem("sidebar") === "collapsed"), []);
  function toggleSidebar() {
    setCollapsed((c) => {
      localStorage.setItem("sidebar", c ? "open" : "collapsed");
      return !c;
    });
  }
  const loadRuns = useCallback(() => api<Run[]>("/runs").then(setRuns).catch(() => {}), []);

  useEffect(() => {
    loadRepos()
      .then(() => loadGithub())
      .catch(() => notify("Cannot reach the Auto-Pilot API. Is `autopilot serve` running?"));
    api<Settings>("/settings").then(setSettings).catch(() => {});
    loadRuns();
    const timer = setInterval(loadRuns, 2000);
    return () => clearInterval(timer);
  }, [loadRepos, loadGithub, loadRuns, notify]);

  // Jira tickets are not tied to a repository: one list, loaded once Jira is connected.
  const jiraConnected = !!settings?.jira_connected;
  const loadJira = useCallback(() => {
    setJira((j) => ({ ...j, loading: true, error: "" }));
    api<Issue[]>("/jira/issues")
      .then((issues) => setJira({ issues, loading: false, error: "" }))
      .catch((e) => setJira({ issues: [], loading: false, error: e.message }));
  }, []);
  useEffect(() => {
    if (jiraConnected) loadJira();
  }, [jiraConnected, settings?.jira_jql, loadJira]);

  async function createRepo(name: string, isPrivate: boolean): Promise<string | null> {
    try {
      const made = await api<{ name: string }>("/github/repos", "POST", { name, private: isPrivate });
      notify(`Created ${made.name}`);
      loadRepos();
      loadGithub();
      return made.name;
    } catch (e) {
      notify((e as Error).message);
      return null;
    }
  }

  useEffect(() => {
    if (!selected) return setIssues([]);
    setIssueState({ loading: true, error: "" });
    api<Issue[]>(`/repos/${selected}/issues`)
      .then((list) => {
        setIssues(list);
        setIssueState({ loading: false, error: "" });
      })
      .catch((e) => {
        setIssues([]);
        setIssueState({ loading: false, error: e.message });
      });
  }, [selected]);

  async function start(path: string, body: unknown, message: string | ((kind: string) => string)) {
    setBusy(true);
    try {
      const reply = await api<{ kind?: string }>(path, "POST", body);
      notify(typeof message === "string" ? message : message(reply?.kind ?? ""));
      setTab("recent"); // show the new run
      loadRuns();
    } catch (e) {
      notify((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function command(text: string) {
    const review = text.match(REVIEW);
    if (review) return start("/reviews", { repo: selected, number: Number(review[1]) }, `Reviewing #${review[1]}…`);
    return start("/tasks", { repo: selected, text }, (kind) =>
      kind === "question" ? "Reading the code… the answer appears below." : "On it. You'll see the pull request here.",
    );
  }

  async function clearRecent() {
    try {
      await api("/runs", "DELETE");
      loadRuns();
    } catch (e) {
      notify((e as Error).message);
    }
  }

  async function saveSettings(changes: Partial<Settings>) {
    try {
      setSettings(await api<Settings>("/settings", "PUT", changes));
    } catch (e) {
      notify((e as Error).message);
    }
  }

  const active = runs.filter((r) => r.status === "running" || r.status === "queued").length;
  const tools: Tool[] = [
    { id: "pulls", label: "Pull requests", icon: GitPullRequest },
    { id: "activity", label: "Activity", icon: Activity, badge: active },
    { id: "schedule", label: "Schedule", icon: CalendarClock },
    { id: "settings", label: "Settings", icon: Settings2 },
  ];
  const titles: Record<string, string> = { pulls: "Pull requests", activity: "Activity", schedule: "Schedule", settings: "Settings" };
  const inset = GAP + (collapsed ? SIDEBAR.closed : SIDEBAR.open); // width the sidebar takes on the left

  return (
    <>
      <Sidebar
        pinned={repos}
        github={github}
        githubError={githubState.error}
        loading={githubState.loading}
        selected={selected}
        collapsed={collapsed}
        onToggle={toggleSidebar}
        onSelect={setSelected}
        onRefresh={() => loadGithub(true)}
        onChange={loadRepos}
        onError={notify}
      />

      <motion.main
        initial={false}
        animate={{ marginLeft: inset }}
        transition={{ type: "spring", stiffness: 380, damping: 36 }}
        className="min-h-screen px-8 pb-36 pt-[14vh]"
      >
        <div className="mx-auto max-w-2xl">
          <motion.h1
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ type: "spring", stiffness: 200, damping: 24 }}
            className="mb-8 text-center text-[44px] font-semibold leading-tight tracking-[-0.03em]"
          >
            What should we ship
            <span className="bg-gradient-to-r from-[#0071e3] to-[#af52de] bg-clip-text text-transparent"> today?</span>
          </motion.h1>

          <CommandBar repo={selected} busy={busy} onSubmit={command} />

          <div className="mt-14">
            <Tabs
              tab={tab}
              onChange={setTab}
              counts={{
                issues: (selected && !issueState.loading ? issues.length : 0) + (jiraConnected && !jira.loading ? jira.issues.length : 0),
                recent: runs.length,
              }}
              action={tab === "recent" && <ClearButton runs={runs} onClear={clearRecent} />}
            />
            {tab === "recent" && <RecentList runs={runs} />}
            {tab === "issues" && (
              <IssueList
                github={{ issues, ...issueState }}
                jira={jira}
                jiraConnected={jiraConnected}
                repos={[...github, ...repos.filter((r) => !github.some((g) => g.name === r.name)).map((r) => ({ name: r.name }))]}
                selected={selected}
                onCreateRepo={createRepo}
                onConnectJira={() => setPanel("settings")}
                onWork={(ref, repo) => start(`/issues/${ref.replace("#", "%23")}/work`, { repo: repo ?? "" }, repo ? `Working on ${ref} in ${repo}…` : `Working on ${ref}. Claude is choosing the repository…`)}
              />
            )}
          </div>
        </div>
      </motion.main>

      <Dock tools={tools} active={panel} inset={inset} onOpen={(id) => setPanel((p) => (p === id ? "" : id))} />

      <Sheet title={titles[panel] ?? ""} open={!!panel} onClose={() => setPanel("")}>
        {panel === "pulls" && <PullsPanel repo={selected} onStarted={loadRuns} onError={notify} />}
        {panel === "activity" && <ActivityPanel runs={runs} />}
        {panel === "schedule" && settings && (
          <SchedulePanel settings={settings} onSave={saveSettings} onRunNow={() => start("/autopilot", {}, "Looking for doable issues…")} />
        )}
        {panel === "settings" && settings && <SettingsPanel settings={settings} onSave={saveSettings} onSettings={setSettings} />}
      </Sheet>

      <AnimatePresence>
        {toast && (
          <motion.div
            initial={{ opacity: 0, y: -20, x: "-50%" }}
            animate={{ opacity: 1, y: 0, x: "-50%" }}
            exit={{ opacity: 0, y: -20, x: "-50%" }}
            className="glass fixed left-1/2 top-5 z-[60] max-w-md rounded-2xl px-4 py-2.5 text-sm shadow-lg"
          >
            {toast}
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
