import { motion } from "framer-motion";
import { Check, Loader2, RotateCcw, Wrench, X } from "lucide-react";
import { useEffect, useState } from "react";
import type { TraceEvent } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Dialog } from "./ui/dialog";

export interface Run { label: string; events: TraceEvent[] }
interface Step extends TraceEvent { tools: TraceEvent[]; notices: string[] }

/** Merge the raw events into one entry per agent visit. */
function toSteps(events: TraceEvent[]) {
  const steps: Step[] = [];
  for (const e of events) {
    const current = steps[steps.length - 1];
    if (e.type === "agent" && e.status === "running") steps.push({ ...e, tools: [], notices: [] });
    else if (!current) continue;
    else if (e.type === "agent") Object.assign(current, e);
    else if (e.type === "tool") current.tools.push(e);
    else current.notices.push(e.message!);
  }
  return steps;
}

const show = (v: unknown) => (typeof v === "string" ? v : JSON.stringify(v));
function Inputs({ data }: { data?: Record<string, unknown> }) {
  const entries = Object.entries(data ?? {});
  if (!entries.length) return null;
  return (
    <dl className="mt-1.5 space-y-0.5 rounded-lg bg-raised px-2.5 py-1.5 text-[11px]">
      {entries.map(([k, v]) => (
        <div key={k} className="flex gap-2"><dt className="shrink-0 text-muted">{k}</dt><dd className="num min-w-0 break-words">{show(v)}</dd></div>
      ))}
    </dl>
  );
}

const ICONS = {
  running: [Loader2, "text-accent border-accent", "Running"], done: [Check, "text-good border-good/50", "Done"],
  retry: [RotateCcw, "text-warn border-warn/50", "Sent back"], error: [X, "text-bad border-bad/50", "Failed"],
} as const;

export default function TraceDrawer({ open, onClose, runs }: { open: boolean; onClose: () => void; runs: Run[] }) {
  const [index, setIndex] = useState(runs.length - 1);
  useEffect(() => setIndex(runs.length - 1), [runs.length, open]);
  const run = runs[index] ?? runs[runs.length - 1];
  const steps = toSteps(run?.events ?? []);
  const total = steps.reduce((sum, s) => sum + (s.ms ?? 0), 0);
  return (
    <Dialog open={open} onClose={onClose} side title="Agent trace" description="What each agent did, with which tool and how long it took">
      {runs.length > 1 && (
        <select aria-label="Which request to show" value={index} onChange={(e) => setIndex(Number(e.target.value))}
          className="mb-4 h-9 w-full rounded-lg border border-line bg-card px-2 text-sm">
          {runs.map((r, i) => <option key={i} value={i}>{r.label}</option>)}
        </select>
      )}
      {!steps.length && <p className="text-sm text-muted">No agent has run yet.</p>}
      <ol>
        {steps.map((s, i) => {
          const [Icon, tone, word] = ICONS[s.status ?? "running"];
          return (
            <motion.li key={i} initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: Math.min(i * 0.04, 0.3) }}
              className="relative flex gap-3 pb-5 last:pb-0">
              {i < steps.length - 1 && <span aria-hidden className="absolute top-8 bottom-1 left-[13px] w-px bg-line" />}
              <span className={cn("grid size-7 shrink-0 place-content-center rounded-full border", tone)}>
                <Icon className={cn("size-3.5", s.status === "running" && "animate-spin")} aria-label={word} />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex items-baseline justify-between gap-2">
                  <h3 className="text-sm font-medium">{s.agent}{!!s.attempt && <span className="ml-2 text-[11px] text-warn">after retry</span>}</h3>
                  <span className="num text-[11px] text-muted">{s.ms !== undefined && `${s.ms} ms`}</span>
                </div>
                <p className="text-xs text-muted">{s.detail}</p>
                {s.notices.map((n, j) => <p key={j} className="mt-1 text-xs text-warn">{n}</p>)}
                <Inputs data={s.inputs} />
                {s.tools.map((t, j) => (
                  <div key={j} className="mt-2 border-l-2 border-line pl-2.5">
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className={cn("flex items-center gap-1.5 font-medium", !t.ok && "text-bad")}><Wrench className="size-3" />{t.tool}</span>
                      <span className="num text-[11px] text-muted">{t.ms} ms</span>
                    </div>
                    <p className="text-[11px] text-muted">{t.detail}</p>
                    <Inputs data={t.inputs} />
                  </div>
                ))}
              </div>
            </motion.li>
          );
        })}
      </ol>
      {total > 0 && <p className="num mt-5 border-t border-line pt-3 text-xs text-muted">Total {(total / 1000).toFixed(2)} s</p>}
    </Dialog>
  );
}
