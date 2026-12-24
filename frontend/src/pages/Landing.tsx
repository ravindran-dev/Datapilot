import { motion } from "framer-motion";
import { CloudSun, GraduationCap, Loader2, ShoppingBag, UploadCloud } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { ErrorBox, Logo, ModeBadge, ThemeToggle } from "@/components/bits";
import { Card, Skeleton } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { Sample, Status } from "@/lib/types";
import { cn, formatNumber } from "@/lib/utils";

const ICONS: Record<string, typeof CloudSun> = { sales: ShoppingBag, student_marks: GraduationCap, weather: CloudSun };

export default function Landing({ status, onOpen }: { status: Status | null; onOpen: (id: string) => void }) {
  const [samples, setSamples] = useState<Sample[] | null>(null);
  const [sampleError, setSampleError] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const retry = useRef<() => void>(() => {});

  const loadSamples = useCallback(() => {
    setSampleError("");
    api.samples().then(setSamples).catch((e) => setSampleError(e.message));
  }, []);
  useEffect(loadSamples, [loadSamples]);

  const open = async (label: string, request: () => Promise<{ id: string }>) => {
    setBusy(label);
    setError("");
    try {
      onOpen((await request()).id);
    } catch (e) {
      setError((e as Error).message);
      setBusy("");
    }
  };
  const upload = (file?: File) => {
    if (!file) return;
    retry.current = () => input.current?.click(); // a bad file needs a different one
    open(file.name, () => api.upload(file));
  };

  return (
    <div className="flex min-h-screen flex-col" onDragOver={(e) => e.preventDefault()} onDrop={(e) => e.preventDefault()}>
      <header className="flex items-center justify-between px-5 py-4 sm:px-8">
        <Logo />
        <div className="flex items-center gap-2"><ModeBadge status={status} /><ThemeToggle /></div>
      </header>
      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center px-5 py-10">
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="text-center">
          <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">From spreadsheet to <span className="gradient-text whitespace-nowrap">clear answers</span></h1>
          <p className="mx-auto mt-4 max-w-xl text-muted">Drop in a CSV or Excel file. A team of agents checks it, charts it, explains it and answers your follow-up questions.</p>
        </motion.div>

        <button type="button" onClick={() => input.current?.click()} disabled={!!busy}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); upload(e.dataTransfer.files[0]); }}
          className={cn("mt-10 flex w-full flex-col items-center gap-3 rounded-xl border-2 border-dashed px-6 py-14 transition-colors",
            over ? "border-accent bg-accent/10" : "border-line bg-card hover:border-accent/60")}>
          {busy ? <Loader2 className="size-10 animate-spin text-accent" /> : <UploadCloud className="size-10 text-accent" />}
          <span className="text-lg font-medium break-all">{busy ? `Reading ${busy}…` : "Drop your file here, or click to browse"}</span>
          <span className="text-sm text-muted">CSV or XLSX, up to 20 MB. Your file stays on this computer.</span>
        </button>
        <input ref={input} type="file" accept=".csv,.xlsx" className="hidden" onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} />
        {error && <ErrorBox message={error} onRetry={() => retry.current()} className="mt-4" />}

        <h2 className="mt-10 mb-3 text-sm font-medium text-muted">Or try a sample dataset</h2>
        {sampleError ? <ErrorBox message={sampleError} onRetry={loadSamples} /> : (
          <div className="grid gap-3 sm:grid-cols-3">
            {samples ? samples.map((s) => {
              const Icon = ICONS[s.key] ?? UploadCloud;
              return (
                <button key={s.key} type="button" disabled={!!busy} className="rounded-xl text-left disabled:opacity-60"
                  onClick={() => { retry.current = () => open(s.name, () => api.useSample(s.key)); retry.current(); }}>
                  <Card className="h-full p-4 transition-colors hover:border-accent">
                    <Icon className="size-5 text-accent2" />
                    <p className="mt-3 text-sm font-medium">{s.name}</p>
                    <p className="mt-1 text-xs text-muted">{s.description}</p>
                    <p className="num mt-3 text-[11px] text-muted">{formatNumber(s.rows)} rows · synthetic</p>
                  </Card>
                </button>
              );
            }) : [0, 1, 2].map((i) => <Skeleton key={i} className="h-36" />)}
          </div>
        )}
      </main>
    </div>
  );
}
