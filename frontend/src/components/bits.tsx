import { AlertTriangle, Cpu, Moon, RotateCw, Sparkles, Sun, WifiOff } from "lucide-react";
import type { Row, Status } from "@/lib/types";
import { cn, formatCell, pretty, toggleTheme, useDark } from "@/lib/utils";
import { Button } from "./ui/button";

export function Logo() {
  return (
    <a href="#/" className="flex items-center gap-2 rounded-lg font-semibold tracking-tight" aria-label="DataPilot home">
      <img src="/favicon.svg" alt="" className="size-7" />
      <span>DataPilot</span>
    </a>
  );
}

export function ThemeToggle() {
  const dark = useDark();
  return (
    <Button variant="ghost" size="icon" onClick={toggleTheme} aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}>
      {dark ? <Sun /> : <Moon />}
    </Button>
  );
}

export function ModeBadge({ status }: { status: Status | null }) {
  if (!status) return null;
  const offline = status.mode === "offline";
  const Icon = offline ? WifiOff : status.provider === "ollama" ? Cpu : Sparkles;
  const title = status.note ?? (offline ? "No AI model configured. Built-in rules plan the analysis."
    : `AI model: ${status.model}${status.fallback ? `. Fallback: ${status.fallback}` : ""}`);
  return (
    <span title={title} className="flex max-w-52 items-center gap-1.5 rounded-full border border-line px-2.5 py-1 text-xs text-muted">
      <Icon className="size-3.5 shrink-0" />
      <span className="truncate">{offline ? "Offline mode" : status.model}</span>
    </span>
  );
}

export function ErrorBox({ message, onRetry, className }: { message: string; onRetry?: () => void; className?: string }) {
  return (
    <div role="alert" className={cn("flex flex-wrap items-center gap-3 rounded-xl border border-bad/40 bg-bad/10 p-4 text-sm", className)}>
      <AlertTriangle className="size-5 shrink-0 text-bad" />
      <p className="min-w-40 flex-1">{message}</p>
      {onRetry && <Button size="sm" onClick={onRetry}><RotateCw />Retry</Button>}
    </div>
  );
}

export function DataTable({ columns, rows, className }: { columns: string[]; rows: Row[]; className?: string }) {
  return (
    <div className={cn("scroll overflow-auto rounded-lg border border-line", className)} tabIndex={0}>
      <table className="w-full text-left text-xs">
        <thead className="sticky top-0 bg-raised">
          <tr>{columns.map((c) => <th key={c} scope="col" className="px-3 py-2 font-medium whitespace-nowrap">{pretty(c)}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-t border-line">
              {columns.map((c) => <td key={c} className={cn("px-3 py-1.5 whitespace-nowrap", typeof r[c] === "number" && "num")}>{formatCell(r[c])}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Code({ code, title }: { code: string; title?: string }) {
  return (
    <div>
      {title && <p className="mb-1 text-[11px] text-muted">{title}</p>}
      <pre tabIndex={0} className="num scroll overflow-auto rounded-lg border border-line bg-raised p-3 text-[11px] leading-relaxed"><code>{code}</code></pre>
    </div>
  );
}
