"use client";

import { motion } from "framer-motion";
import type { LucideIcon } from "lucide-react";
import { useState } from "react";

export type Tool = { id: string; label: string; icon: LucideIcon; badge?: number };

/**
 * A macOS-style dock: tools float at the bottom and grow under the pointer.
 * Centered on the main area, not the window: `inset` is the width the sidebar takes on the left.
 */
export function Dock({ tools, active, inset, onOpen }: { tools: Tool[]; active: string; inset: number; onOpen: (id: string) => void }) {
  const [hover, setHover] = useState<number | null>(null);
  return (
    <motion.nav
      initial={{ y: 80, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ type: "spring", stiffness: 260, damping: 24, delay: 0.2 }}
      style={{ left: `calc(50% + ${inset / 2}px)` }}
      className="glass-strong fixed bottom-5 z-30 transition-[left] duration-300 flex -translate-x-1/2 items-end gap-1.5 rounded-[22px] p-2 shadow-[0_12px_40px_rgb(0_0_0/0.12)]"
      onMouseLeave={() => setHover(null)}
    >
      {tools.map((tool, index) => {
        const distance = hover === null ? 3 : Math.abs(hover - index);
        const size = distance === 0 ? 54 : distance === 1 ? 46 : 42;
        const Icon = tool.icon;
        return (
          <div key={tool.id} className="relative flex flex-col items-center">
            {hover === index && (
              <motion.span initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} className="glass absolute -top-9 whitespace-nowrap rounded-lg px-2 py-1 text-xs font-medium">
                {tool.label}
              </motion.span>
            )}
            <motion.button
              aria-label={tool.label}
              onMouseEnter={() => setHover(index)}
              onClick={() => onOpen(tool.id)}
              animate={{ width: size, height: size }}
              whileTap={{ scale: 0.88 }}
              transition={{ type: "spring", stiffness: 400, damping: 22 }}
              className={`relative grid place-items-center rounded-2xl transition-colors ${active === tool.id ? "bg-accent text-white" : "bg-white/70 text-ink hover:bg-white dark:bg-white/10"}`}
            >
              <Icon className="size-[45%]" strokeWidth={1.8} />
              {!!tool.badge && (
                <span className="absolute -right-1 -top-1 grid min-w-4 place-items-center rounded-full bg-bad px-1 text-[10px] font-semibold text-white">{tool.badge}</span>
              )}
            </motion.button>
            {/* Sits in the dock's bottom padding, so it adds no height. */}
            <span className={`absolute -bottom-[5px] size-1 rounded-full ${active === tool.id ? "bg-ink/60" : "bg-transparent"}`} />
          </div>
        );
      })}
    </motion.nav>
  );
}
