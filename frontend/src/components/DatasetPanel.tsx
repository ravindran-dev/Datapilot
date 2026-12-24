import { motion } from "framer-motion";
import { Binary, Calendar, Download, Hash, KeyRound, Loader2, Sparkles, Tag, Type } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import type { Column, Profile, Session } from "@/lib/types";
import { formatNumber, pretty } from "@/lib/utils";
import { api } from "@/lib/api";
import type { ColumnDetail } from "@/lib/types";
import { DataTable, ErrorBox } from "./bits";
import ChartCard from "./ChartCard";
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

function ColumnDialog({ id, name, onClose }: { id: string; name: string; onClose: () => void }) {
  const [detail, setDetail] = useState<ColumnDetail | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    setError("");
    api.column(id, name).then(setDetail).catch((e) => setError(e.message));
  }, [id, name]);
  useEffect(load, [load]);
  const stats = detail ? { ...detail.info.stats, "distinct values": detail.info.unique, missing: detail.info.missing,
    ...(detail.info.kind === "numeric" ? { outliers: detail.info.outliers } : {}) } : {};
  return (
    <Dialog open onClose={onClose} title={pretty(name)} description="Column explorer: computed directly, without the AI model">
      {error ? <ErrorBox message={error} onRetry={load} /> : !detail ? <Skeleton className="h-72" /> : (
        <div className="space-y-4">
          <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {Object.entries(stats).map(([k, v]) => (
              <div key={k} className="rounded-lg border border-line px-3 py-2">
                <dt className="text-[11px] text-muted">{k}</dt>
                <dd className="num text-sm">{typeof v === "number" ? formatNumber(v) : String(v)}</dd>
              </div>
            ))}
          </dl>
          {detail.note && <p className="text-sm text-muted">{detail.note}</p>}
          {detail.chart && <ChartCard chart={detail.chart} />}
        </div>
      )}
    </Dialog>
  );
}

function CleanDialog({ id, profile, onClose }: { id: string; profile: Profile; onClose: () => void }) {
  const [duplicates, setDuplicates] = useState(profile.duplicate_rows > 0);
  const [fill, setFill] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const apply = async () => {
    setBusy(true);
    setError("");
    try {
      const next = await api.clean(id, { remove_duplicates: duplicates, fill_missing: fill });
      window.location.hash = `/s/${next.id}`;
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };
  const option = (checked: boolean, set: (v: boolean) => void, title: string, text: string, off: boolean) => (
    <label className="flex gap-3 rounded-lg border border-line p-3">
      <input type="checkbox" checked={checked} disabled={off} onChange={(e) => set(e.target.checked)} className="mt-1 accent-indigo-500" />
      <span><span className="block text-sm font-medium">{title}</span><span className="text-xs text-muted">{text}</span></span>
    </label>
  );
  return (
    <Dialog open onClose={onClose} title="Clean data" description="Makes a cleaned copy and analyses it. Your original file is not changed." className="max-w-lg">
      <div className="space-y-3">
        {option(duplicates, setDuplicates, "Remove duplicate rows", `${formatNumber(profile.duplicate_rows)} found`, !profile.duplicate_rows)}
        {option(fill, setFill, "Fill missing values", `${formatNumber(profile.missing_cells)} gaps: numbers get the median, text gets "Unknown"`, !profile.missing_cells)}
        {error && <ErrorBox message={error} />}
        <Button variant="primary" className="w-full" disabled={busy || (!duplicates && !fill)} onClick={apply}>
          {busy ? <Loader2 className="animate-spin" /> : <Sparkles />}Clean and re-analyse
        </Button>
      </div>
    </Dialog>
  );
}

export default function DatasetPanel({ id, name, profile, preview }: { id: string; name: string; profile: Profile | null; preview: Session["preview"] }) {
  const [open, setOpen] = useState(false);
  const [column, setColumn] = useState("");
  const [cleaning, setCleaning] = useState(false);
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
        <div className="mt-3 grid grid-cols-2 gap-2">
          <Button size="sm" onClick={() => setOpen(true)}>Preview rows</Button>
          <Button size="sm" onClick={() => setCleaning(true)} disabled={!profile.duplicate_rows && !profile.missing_cells}><Sparkles />Clean data</Button>
        </div>
        <Button size="sm" variant="ghost" className="mt-1 w-full" asChild><a href={`/api/sessions/${id}/data.csv`} download><Download />Download CSV</a></Button>
      </Card>
      <Card className="p-2">
        <h2 className="px-2 py-2 text-xs font-medium text-muted">Columns · click to explore</h2>
        <ul>
          {profile.columns.map((col) => {
            const [Icon, label] = KINDS[col.kind];
            return (
              <li key={col.name}>
                <button type="button" onClick={() => setColumn(col.name)} className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-raised">
                <Icon className="size-3.5 shrink-0 text-accent" aria-hidden />
                <span className="min-w-0 flex-1 truncate" title={col.name}>{pretty(col.name)}</span>
                {col.missing > 0
                  ? <span className="num text-[11px] text-warn" title={`${label} column with ${col.missing} missing values`}>{col.missing} gaps</span>
                  : <span className="text-[11px] text-muted">{label}</span>}
                </button>
              </li>
            );
          })}
        </ul>
      </Card>
      {column && <ColumnDialog id={id} name={column} onClose={() => setColumn("")} />}
      {cleaning && <CleanDialog id={id} profile={profile} onClose={() => setCleaning(false)} />}
      <Dialog open={open} onClose={() => setOpen(false)} title="Data preview" description={`The first ${preview.rows.length} rows of ${name}`}>
        <DataTable columns={preview.columns} rows={preview.rows.map((r) => Object.fromEntries(preview.columns.map((c, i) => [c, r[i]])))} />
      </Dialog>
    </div>
  );
}
