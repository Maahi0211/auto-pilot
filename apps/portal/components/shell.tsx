"use client";

import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { type FormEvent, type ReactNode, useState } from "react";
import { api, type AuthStatus } from "@/lib/api";
import { Button, Card, ErrorNote, Field, inputClass } from "./ui";

const LINKS = [
  ["/tasks", "Tasks"],
  ["/runs", "Runs"],
  ["/repositories", "Repositories"],
  ["/settings", "Settings"],
] as const;

export function Shell({ children }: { children: ReactNode }) {
  const [client] = useState(
    () => new QueryClient({ defaultOptions: { queries: { retry: false } } }),
  );
  return (
    <QueryClientProvider client={client}>
      <Gate>{children}</Gate>
    </QueryClientProvider>
  );
}

function Gate({ children }: { children: ReactNode }) {
  const path = usePathname();
  const queries = useQueryClient();
  const status = useQuery({
    queryKey: ["auth"],
    queryFn: () => api<AuthStatus>("/auth/status"),
    refetchInterval: 10_000,
  });
  const refresh = () => queries.invalidateQueries();
  const logout = useMutation({ mutationFn: () => api("/auth/logout", "POST"), onSuccess: refresh });
  const resume = useMutation({
    mutationFn: () => api("/control", "PUT", { paused: false }),
    onSuccess: refresh,
  });

  if (status.isPending) return <p className="p-8 text-sm text-muted">Loading…</p>;
  if (status.isError)
    return (
      <div className="mx-auto max-w-md space-y-3 p-8">
        <ErrorNote error={status.error} />
        <p className="text-sm text-muted">Is the API running? Start it with scripts/start.sh.</p>
      </div>
    );
  if (!status.data.authenticated) return <SignIn first={status.data.setup_required} />;

  return (
    <div className="mx-auto max-w-6xl px-4 pb-16">
      <header className="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-line py-4">
        <span className="font-semibold">Auto-Pilot</span>
        <nav className="flex gap-4 text-sm">
          {LINKS.map(([href, label]) => (
            <Link key={href} href={href} className={path.startsWith(href) ? "font-semibold text-accent" : "text-muted"}>
              {label}
            </Link>
          ))}
        </nav>
        <Button className="ml-auto" onClick={() => logout.mutate()}>
          Sign out
        </Button>
      </header>
      {status.data.paused && (
        <div className="mt-4 flex items-center gap-3 rounded-md border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-sm">
          Paused: runners get no new work.
          <Button onClick={() => resume.mutate()}>Resume</Button>
        </div>
      )}
      <main className="space-y-4 pt-6">{children}</main>
    </div>
  );
}

function SignIn({ first }: { first: boolean }) {
  const queries = useQueryClient();
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const submit = useMutation({
    mutationFn: () => api(first ? "/auth/setup" : "/auth/login", "POST", { password }),
    onSuccess: () => queries.invalidateQueries(),
  });
  const mismatch = first && again !== "" && again !== password;
  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!first || again === password) submit.mutate();
  }
  return (
    <div className="mx-auto max-w-sm pt-24">
      <Card title={first ? "Set up Auto-Pilot" : "Sign in to Auto-Pilot"}>
        <form onSubmit={onSubmit} className="space-y-3">
          <Field label="Password" hint={first ? "At least 8 characters. Stored only as a hash, on this machine." : undefined}>
            <input className={inputClass} type="password" required minLength={8} autoFocus value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          {first && (
            <Field label="Repeat password">
              <input className={inputClass} type="password" required value={again} onChange={(e) => setAgain(e.target.value)} />
            </Field>
          )}
          {mismatch && <ErrorNote error="The passwords differ." />}
          <ErrorNote error={submit.error} />
          <Button type="submit" variant="primary" disabled={submit.isPending || mismatch}>
            {first ? "Create password" : "Sign in"}
          </Button>
        </form>
      </Card>
    </div>
  );
}
