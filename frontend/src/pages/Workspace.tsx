import { motion } from "framer-motion";
import { Activity, FileText, Lightbulb, Loader2, Upload } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { DataTable, ErrorBox, Logo, ModeBadge, ThemeToggle } from "@/components/bits";
import ChartCard from "@/components/ChartCard";
import ChatPanel, { type Pending } from "@/components/ChatPanel";
import DatasetPanel from "@/components/DatasetPanel";
import ReportDialog from "@/components/ReportDialog";
import TraceDrawer, { type Run } from "@/components/TraceDrawer";
import { Button } from "@/components/ui/button";
import { Card, Skeleton } from "@/components/ui/card";
import { api, ApiError, stream } from "@/lib/api";
import type { ChartType, Message, Result, Session, Status, StreamEvent, TraceEvent } from "@/lib/types";
import { cn, compactNumber, formatNumber } from "@/lib/utils";

type Tab = "data" | "dashboard" | "chat";

export default function Workspace({ id, status }: { id: string; status: Status | null }) {
  const [session, setSession] = useState<Session | null>(null);
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [analysing, setAnalysing] = useState(false);
  const [analyseError, setAnalyseError] = useState("");
  const [streamed, setStreamed] = useState("");
  const [liveTrace, setLiveTrace] = useState<TraceEvent[]>([]);
  const [pending, setPending] = useState<Pending | null>(null);
  const [chatError, setChatError] = useState("");
  const [types, setTypes] = useState<Record<string, ChartType>>({});
  const [traceOpen, setTraceOpen] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const [tab, setTab] = useState<Tab>("dashboard");
  const lastQuestion = useRef("");
  const started = useRef(false);

  const load = useCallback(async () => {
    const s = await api.session(id);
    setSession(s);
    return s;
  }, [id]);

  const track = (e: StreamEvent) => {
    if (e.type === "agent" || e.type === "tool" || e.type === "notice") setLiveTrace((t) => [...t, e]);
  };

  const analyse = useCallback(async () => {
    setAnalysing(true);
    setAnalyseError("");
    setStreamed("");
    setLiveTrace([]);
    try {
      await stream(`/api/sessions/${id}/analyse`, {}, (e) => {
        track(e);
        if (e.type === "profile") setSession((s) => s && { ...s, profile: e.profile, kpis: e.kpis });
        if (e.type === "token") setStreamed((t) => t + e.text);
      });
      await load();
    } catch (e) {
      setAnalyseError((e as Error).message);
    } finally {
      setAnalysing(false);
    }
  }, [id, load]);

  const start = useCallback(() => {
    setLoadError(null);
    load().then((s) => { if (!s.overview) analyse(); }).catch(setLoadError);
  }, [load, analyse]);
  useEffect(() => {
    if (!started.current) { started.current = true; start(); }
  }, [start]);

  const ask = async (question: string) => {
    lastQuestion.current = question;
    setChatError("");
    setLiveTrace([]);
    setPending({ question, text: "", step: "Starting…" });
    setTab("chat");
    try {
      await stream(`/api/sessions/${id}/chat`, { question }, (e) => {
        track(e);
        if (e.type === "agent" && e.status === "running") setPending((p) => p && { ...p, step: `${e.agent}: ${e.detail}…` });
        if (e.type === "token") setPending((p) => p && { ...p, text: p.text + e.text });
      });
      await load();
    } catch (e) {
      setChatError((e as Error).message);
    } finally {
      setPending(null);
    }
  };

  if (loadError) {
    return (
      <div className="mx-auto max-w-lg space-y-4 p-6 pt-24">
        <Logo />
        <ErrorBox message={loadError.message} onRetry={loadError.status === 404 ? undefined : start} />
        <Button asChild><a href="#/"><Upload />Upload a file</a></Button>
      </div>
    );
  }

  const result: Result | null = session?.overview ?? null;
  const profile = session?.profile ?? null;
  const kpis = session?.kpis ?? null;
  const messages: Message[] = session?.messages ?? [];
  const busy = analysing || !!pending;

  const runs: Run[] = [
    ...(session?.trace.length ? [{ label: "Overview analysis", events: session.trace }] : []),
    ...messages.flatMap((m, i) => (m.role === "assistant" && m.trace ? [{ label: messages[i - 1]?.content ?? "Question", events: m.trace }] : [])),
    ...(busy || analyseError || chatError ? [{ label: "Current request", events: liveTrace }] : []),
  ];
  const running = [...liveTrace].reverse().find((e) => e.type === "agent");
  const notices = [...new Set((analysing ? liveTrace : session?.trace ?? []).flatMap((e) => (e.type === "notice" ? [e.message!] : [])))];
  const column = (t: Tab) => cn(tab !== t && "max-xl:hidden");

  return (
    <div className="flex h-dvh flex-col">
      <header className="flex items-center gap-2 border-b border-line px-4 py-2.5">
        <Logo />
        <span className="ml-2 hidden truncate text-sm text-muted md:block">{session?.name}</span>
        <div className="ml-auto flex items-center gap-1.5">
          <span className="hidden sm:block"><ModeBadge status={status} /></span>
          <Button size="sm" onClick={() => setTraceOpen(true)} aria-label="Agent trace">
            {busy ? <Loader2 className="animate-spin" /> : <Activity />}<span className="hidden sm:inline">Agent trace</span>
          </Button>
          <Button size="sm" onClick={() => setReportOpen(true)} disabled={!result} aria-label="Report"><FileText /><span className="hidden sm:inline">Report</span></Button>
          <Button size="sm" asChild><a href="#/" aria-label="New file"><Upload /><span className="hidden sm:inline">New file</span></a></Button>
          <ThemeToggle />
        </div>
      </header>

      <nav className="flex gap-1 border-b border-line px-3 py-1.5 xl:hidden" aria-label="Panels">
        {(["data", "dashboard", "chat"] as const).map((t) => (
          <Button key={t} variant="ghost" size="sm" aria-current={tab === t} onClick={() => setTab(t)} className={cn("flex-1 capitalize", tab === t && "bg-raised text-text")}>{t}</Button>
        ))}
      </nav>

      <div className="grid min-h-0 flex-1 xl:grid-cols-[280px_minmax(0,1fr)_370px]">
        <aside className={cn("scroll min-h-0 overflow-y-auto p-4 xl:border-r xl:border-line", column("data"))} aria-label="Dataset">
          {session ? <DatasetPanel id={id} name={session.name} profile={profile} preview={session.preview} /> : <Skeleton className="h-80" />}
        </aside>

        <main className={cn("scroll min-h-0 overflow-y-auto p-4 sm:p-5", column("dashboard"))}>
          <div className="mx-auto max-w-5xl space-y-5">
            {analyseError && <ErrorBox message={analyseError} onRetry={analyse} />}
            {notices.map((n) => <p key={n} role="status" className="rounded-xl border border-warn/40 bg-warn/10 px-4 py-2 text-xs">{n}</p>)}
            {analysing && (
              <p role="status" className="flex items-center gap-2 text-sm text-muted">
                <Loader2 className="size-4 animate-spin text-accent" />{running ? `${running.agent}: ${running.detail}` : "Starting the agents…"}
              </p>
            )}

            <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              {kpis ? kpis.map((k, i) => (
                <motion.div key={k.label} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}>
                  <Card className="h-full p-4">
                    <p className="text-xs text-muted">{k.label}</p>
                    <p className="num mt-1.5 text-2xl font-semibold" title={formatNumber(k.value)}>{compactNumber(k.value)}</p>
                    <p className="mt-1 text-[11px] text-muted">{k.hint}</p>
                  </Card>
                </motion.div>
              )) : [0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-24" />)}
            </div>

            {(result || streamed) && (
              <Card className="border-l-4 border-l-accent p-4">
                <h2 className="text-xs font-medium text-muted">Summary</h2>
                <p className="mt-1 text-sm leading-relaxed">{analysing ? streamed : result?.text}</p>
              </Card>
            )}

            {result ? (
              <>
                {result.charts.length > 0 ? (
                  <div className="grid gap-4 2xl:grid-cols-2 min-[1900px]:grid-cols-3">
                    {result.charts.map((c, i) => (
                      <ChartCard key={c.id} chart={c} type={types[c.id] ?? c.type} onType={(t) => setTypes((all) => ({ ...all, [c.id]: t }))}
                        className={cn(i === 0 && "2xl:col-span-2 min-[1900px]:col-span-3")} />
                    ))}
                  </div>
                ) : <Card className="p-6 text-center text-sm text-muted">This dataset has nothing to chart. Ask a question in the chat instead.</Card>}
                {result.tables.map((t) => <DataTable key={t.title} columns={t.columns} rows={t.rows} />)}
                <section aria-label="Insights">
                  <h2 className="mb-3 text-sm font-semibold">Insights</h2>
                  <div className="grid gap-3 md:grid-cols-2">
                    {result.insights.map((i) => (
                      <Card key={i.result_id} className="p-4">
                        <h3 className="flex items-start gap-2 text-sm font-medium"><Lightbulb className="mt-0.5 size-4 shrink-0 text-accent2" />{i.title}</h3>
                        <p className="mt-2 text-sm leading-relaxed text-muted">{i.text}</p>
                      </Card>
                    ))}
                  </div>
                </section>
              </>
            ) : !analyseError && (
              <div className="grid gap-4 2xl:grid-cols-2"><Skeleton className="h-72 2xl:col-span-2" /><Skeleton className="h-72" /><Skeleton className="h-72" /></div>
            )}
          </div>
        </main>

        <aside className={cn("min-h-0 xl:border-l xl:border-line", column("chat"))}>
          <ChatPanel messages={messages} pending={pending} error={chatError} onRetry={() => ask(lastQuestion.current)}
            onAsk={ask} suggestions={session?.suggestions ?? []} disabled={analysing || !profile} />
        </aside>
      </div>

      <TraceDrawer open={traceOpen} onClose={() => setTraceOpen(false)} runs={runs} />
      {session && result && kpis && (
        <ReportDialog open={reportOpen} onClose={() => setReportOpen(false)} session={session} result={result} kpis={kpis} messages={messages} types={types} />
      )}
    </div>
  );
}
