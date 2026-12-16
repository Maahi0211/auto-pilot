import type { ReactNode } from "react";

/**
 * Just enough Markdown for Claude's answers: headings, bullet and numbered lists, code blocks,
 * **bold** and `code`. Everything is rendered as text, never as HTML.
 */
export function Markdown({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  const lines = text.split("\n");
  let list: { ordered: boolean; items: string[] } | null = null;
  const flush = () => {
    if (!list) return;
    const Tag = list.ordered ? "ol" : "ul";
    blocks.push(
      <Tag key={blocks.length} className={`my-2 space-y-1 pl-5 ${list.ordered ? "list-decimal" : "list-disc"}`}>
        {list.items.map((item, i) => <li key={i}>{inline(item)}</li>)}
      </Tag>,
    );
    list = null;
  };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const item = line.match(/^\s*(?:([-*])|(\d+)[.)])\s+(.*)$/);
    if (item) {
      const ordered = !!item[2];
      if (list && list.ordered !== ordered) flush();
      list ??= { ordered, items: [] };
      list.items.push(item[3]);
      continue;
    }
    flush();
    if (line.startsWith("```")) {
      const code: string[] = [];
      while (++i < lines.length && !lines[i].startsWith("```")) code.push(lines[i]);
      blocks.push(<pre key={blocks.length} className="my-2 overflow-auto rounded-xl bg-black/[0.04] p-3 font-mono text-xs">{code.join("\n")}</pre>);
    } else if (/^#{1,6}\s/.test(line)) {
      blocks.push(<p key={blocks.length} className="mb-1 mt-3 font-semibold">{inline(line.replace(/^#+\s/, ""))}</p>);
    } else if (line.trim()) {
      blocks.push(<p key={blocks.length} className="my-2">{inline(line)}</p>);
    }
  }
  flush();
  return <div className="text-sm leading-relaxed [&>*:first-child]:mt-0">{blocks}</div>;
}

function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2)
      return <code key={i} className="rounded bg-black/[0.05] px-1 font-mono text-[0.85em] dark:bg-white/10">{part.slice(1, -1)}</code>;
    return part;
  });
}
