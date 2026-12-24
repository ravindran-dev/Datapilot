import { motion } from "framer-motion";
import { Binary, Calendar, Hash, KeyRound, Tag, Type } from "lucide-react";
import { useState } from "react";
import type { Column, Profile, Session } from "@/lib/types";
import { formatNumber, pretty } from "@/lib/utils";
import { DataTable } from "./bits";
import { Button } from "./ui/button";
import { Card, Skeleton } from "./ui/card";
import { Dialog } from "./ui/dialog";

const KINDS: Record<Column["kind"], [typeof Hash, string]> = {
  numeric: [Hash, "number"], datetime: [Calendar, "date"], category: [Tag, "category"],
  boolean: [Binary, "yes/no"], id: [KeyRound, "id"], text: [Type, "text"],
};

function QualityRing({ score }: { score: number }) {
  const r = 42, c = 2 * Math.PI * r;
  const tone = score >= 85 ? "var(--good)" : score >= 60 ? "var(--warn)" : "var(--bad)";
  return (
    <div className="relative size-24 shrink-0" role="img" aria-label={`Data quality score ${score} out of 100`}>
      <svg viewBox="0 0 100 100" className="size-full -rotate-90">
        <circle cx="50" cy="50" r={r} fill="none" stroke="var(--raised)" strokeWidth="9" />
        <motion.circle cx="50" cy="50" r={r} fill="none" stroke={tone} strokeWidth="9" strokeLinecap="round" strokeDasharray={c}
          initial={{ strokeDashoffset: c }} animate={{ strokeDashoffset: c * (1 - score / 100) }} transition={{ duration: 0.9, ease: "easeOut" }} />
      </svg>
      <div className="absolute inset-0 grid place-content-center text-center">
        <span className="num text-2xl font-semibold">{score}</span>
        <span className="text-[11px] text-muted">quality</span>
      </div>
    </div>
  );
}

export default function DatasetPanel({ name, profile, preview }: { name: string; profile: Profile | null; preview: Session["preview"] }) {
  const [open, setOpen] = useState(false);
  if (!profile) return <div className="space-y-3"><Skeleton className="h-36" /><Skeleton className="h-72" /></div>;
  const q = profile.quality;
  return (
    <div className="space-y-4">
      <Card className="p-4">
        <h2 className="truncate text-sm font-semibold" title={name}>{name}</h2>
        <p className="num mt-0.5 text-xs text-muted">{formatNumber(profile.rows)} rows · {profile.column_count} columns</p>
        <div className="mt-3 flex items-center gap-3">
          <QualityRing score={q.score} />
          <dl className="min-w-0 flex-1 space-y-1 text-xs">
            {([["Complete", q.completeness], ["Unique", q.uniqueness], ["In range", q.consistency]] as const).map(([k, v]) => (
              <div key={k} className="flex justify-between gap-2"><dt className="text-muted">{k}</dt><dd className="num">{v}%</dd></div>
            ))}
          </dl>
        </div>
        <p className="mt-3 text-xs text-muted">
          <span className="num">{formatNumber(profile.missing_cells)}</span> missing values · <span className="num">{formatNumber(profile.duplicate_rows)}</span> duplicate rows
        </p>
        <Button size="sm" className="mt-3 w-full" onClick={() => setOpen(true)}>Preview rows</Button>
      </Card>
      <Card className="p-2">
        <h2 className="px-2 py-2 text-xs font-medium text-muted">Columns</h2>
        <ul>
          {profile.columns.map((col) => {
            const [Icon, label] = KINDS[col.kind];
            return (
              <li key={col.name} className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-raised">
                <Icon className="size-3.5 shrink-0 text-accent" aria-hidden />
                <span className="min-w-0 flex-1 truncate" title={col.name}>{pretty(col.name)}</span>
                {col.missing > 0
                  ? <span className="num text-[11px] text-warn" title={`${label} column with ${col.missing} missing values`}>{col.missing} gaps</span>
                  : <span className="text-[11px] text-muted">{label}</span>}
              </li>
            );
          })}
        </ul>
      </Card>
      <Dialog open={open} onClose={() => setOpen(false)} title="Data preview" description={`The first ${preview.rows.length} rows of ${name}`}>
        <DataTable columns={preview.columns} rows={preview.rows.map((r) => Object.fromEntries(preview.columns.map((c, i) => [c, r[i]])))} />
      </Dialog>
    </div>
  );
}
