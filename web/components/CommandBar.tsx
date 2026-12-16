"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ArrowUp, Sparkles } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";

const HINTS = [
  "Fix the login redirect loop…",
  "owner/repo#12 to work on a GitHub issue",
  "PROJ-42 to work on a Jira issue",
  "How does sign-in work? Ask anything about the code",
  "review #7 to review a pull request",
  "Add dark mode to the settings page…",
];

type Props = { repo: string; busy: boolean; onSubmit: (text: string) => Promise<void> };

/** The type bar: a task in plain words, a question, an issue ref, or "review #N". */
export function CommandBar({ repo, busy, onSubmit }: Props) {
  const [text, setText] = useState("");
  const [hint, setHint] = useState(0);
  const [focused, setFocused] = useState(false);

  useEffect(() => {
    const timer = setInterval(() => setHint((h) => (h + 1) % HINTS.length), 3200);
    return () => clearInterval(timer);
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!text.trim() || busy) return;
    await onSubmit(text.trim());
    setText("");
  }

  return (
    <form onSubmit={submit} className="w-full">
      <motion.div
        animate={{ scale: focused ? 1.015 : 1, boxShadow: focused ? "0 20px 60px rgb(0 113 227 / 0.18)" : "0 10px 40px rgb(0 0 0 / 0.07)" }}
        transition={{ type: "spring", stiffness: 300, damping: 25 }}
        className="glass relative flex items-center gap-3 rounded-[28px] py-3 pl-5 pr-3"
      >
        <Sparkles className="size-5 shrink-0 text-accent" />
        <div className="relative flex-1">
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            onFocus={() => setFocused(true)}
            onBlur={() => setFocused(false)}
            className="relative z-10 w-full bg-transparent py-2 text-[17px] outline-none"
            aria-label="Tell Auto-Pilot what to do"
          />
          {!text && (
            <AnimatePresence mode="wait">
              <motion.span
                key={hint}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.25 }}
                className="pointer-events-none absolute inset-y-0 left-0 flex items-center text-[17px] text-muted"
              >
                {HINTS[hint]}
              </motion.span>
            </AnimatePresence>
          )}
        </div>
        <motion.button
          whileTap={{ scale: 0.9 }}
          disabled={!text.trim() || busy}
          className="grid size-10 shrink-0 place-items-center rounded-full bg-accent text-white transition disabled:opacity-30"
          aria-label="Run"
        >
          <ArrowUp className="size-5" />
        </motion.button>
      </motion.div>
      <p className="mt-3 text-center text-xs text-muted">
        {repo ? (
          <>
            Working in <span className="font-medium text-ink">{repo}</span>. Ask a question to get an answer; give a task to get a pull request you can merge.
          </>
        ) : (
          "Choose a repository on the left, or type an issue like owner/repo#12."
        )}
      </p>
    </form>
  );
}
