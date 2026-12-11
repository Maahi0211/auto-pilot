"use client";

import type { ButtonHTMLAttributes, ReactNode } from "react";

export function Button({
  variant = "secondary",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger" }) {
  const styles = {
    primary: "bg-accent text-white dark:text-black border-transparent",
    secondary: "bg-panel border-line hover:border-accent",
    danger: "bg-panel border-line text-red-600 dark:text-red-400 hover:border-red-500",
  };
  return (
    <button
      type="button"
      className={`rounded-md border px-3 py-1.5 text-sm font-medium disabled:opacity-50 ${styles[variant]} ${className}`}
      {...props}
    />
  );
}

export function Card({ title, actions, children }: { title?: ReactNode; actions?: ReactNode; children: ReactNode }) {
  return (
    <section className="rounded-lg border border-line bg-panel">
      {(title || actions) && (
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
          <h2 className="font-semibold">{title}</h2>
          <div className="flex flex-wrap gap-2">{actions}</div>
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export const inputClass =
  "w-full rounded-md border border-line bg-bg px-3 py-1.5 text-sm outline-none focus:border-accent";

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: ReactNode }) {
  return (
    <label className="block space-y-1 text-sm">
      <span className="font-medium">{label}</span>
      {children}
      {hint && <span className="block text-xs text-muted">{hint}</span>}
    </label>
  );
}

export function ErrorNote({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <p role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm">
      {error instanceof Error ? error.message : String(error)}
    </p>
  );
}

const TONES: Record<string, string> = {
  pr_created: "bg-green-500/15 text-green-700 dark:text-green-300",
  done: "bg-green-500/15 text-green-700 dark:text-green-300",
  merged: "bg-green-500/15 text-green-700 dark:text-green-300",
  running: "bg-blue-500/15 text-blue-700 dark:text-blue-300",
  active: "bg-blue-500/15 text-blue-700 dark:text-blue-300",
  in_review: "bg-violet-500/15 text-violet-700 dark:text-violet-300",
  awaiting_approval: "bg-amber-500/20 text-amber-800 dark:text-amber-300",
  needs_clarification: "bg-amber-500/20 text-amber-800 dark:text-amber-300",
  blocked: "bg-amber-500/20 text-amber-800 dark:text-amber-300",
  failed: "bg-red-500/15 text-red-700 dark:text-red-300",
  rejected: "bg-red-500/15 text-red-700 dark:text-red-300",
};

export function Badge({ value }: { value: string }) {
  return (
    <span className={`inline-block whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${TONES[value] ?? "bg-gray-500/15"}`}>
      {value.replaceAll("_", " ")}
    </span>
  );
}

export function Table({ head, children, empty }: { head: string[]; children: ReactNode[]; empty: string }) {
  if (children.length === 0) return <p className="text-sm text-muted">{empty}</p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="text-xs uppercase text-muted">
          <tr>
            {head.map((label) => (
              <th key={label} className="px-2 py-2 font-medium">
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">{children}</tbody>
      </table>
    </div>
  );
}

export const cell = "px-2 py-2 align-top";

export function Code({ children, className = "" }: { children: string; className?: string }) {
  return (
    <pre className={`max-h-[28rem] overflow-auto whitespace-pre-wrap break-words rounded-md border border-line bg-bg p-3 font-mono text-xs ${className}`}>
      {children}
    </pre>
  );
}
