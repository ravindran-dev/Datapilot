import { Download, Loader2 } from "lucide-react";
import { useMemo, useState } from "react";
import { chartPng } from "@/charts/option";
import { api } from "@/lib/api";
import type { ChartType, Kpi, Message, Result, Session } from "@/lib/types";
import { formatNumber } from "@/lib/utils";
import { ErrorBox } from "./bits";
import { Button } from "./ui/button";
import { Dialog } from "./ui/dialog";

/** Preview of the report on a white page, then the same content as a PDF. */
export default function ReportDialog({ open, onClose, session, result, kpis, messages, types }: {
  open: boolean; onClose: () => void; session: Session; result: Result; kpis: Kpi[]; messages: Message[]; types: Record<string, ChartType>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const images = useMemo(
    () => (open ? Object.fromEntries(result.charts.map((c) => [c.id, chartPng(c, types[c.id] ?? c.type, false)])) : {}),
    [open, result, types],
  );

  const download = async () => {
    setBusy(true);
    setError("");
    try {
      const url = URL.createObjectURL(await api.report(session.id, images));
      const a = document.createElement("a");
      a.href = url;
      a.download = `datapilot_${session.name.replace(/\.\w+$/, "")}.pdf`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const asked = messages.flatMap((m, i) => (m.role === "user" && messages[i + 1] ? [[m.content, messages[i + 1].content]] : []));
  const chartFor = (id: string) => result.charts.find((c) => c.result_id === id);

  return (
    <Dialog open={open} onClose={onClose} title="Report" description="Preview, then export to PDF">
      {error && <ErrorBox message={error} onRetry={download} className="mb-4" />}
      <div className="mb-4 flex justify-end">
        <Button variant="primary" onClick={download} disabled={busy}>
          {busy ? <Loader2 className="animate-spin" /> : <Download />}{busy ? "Building PDF…" : "Export PDF"}
        </Button>
      </div>
      <article className="mx-auto max-w-2xl rounded-lg bg-white p-6 text-slate-900 sm:p-10">
        <h1 className="text-2xl font-bold">DataPilot analysis report</h1>
        <p className="text-xs text-slate-500">{session.name}</p>
        <h2 className="mt-6 font-semibold text-indigo-600">Summary</h2>
        <p className="mt-1 text-sm leading-relaxed">{result.text}</p>
        <h2 className="mt-6 font-semibold text-indigo-600">Data at a glance</h2>
        <dl className="mt-2 grid grid-cols-2 gap-x-6 text-sm">
          {kpis.map((k) => (
            <div key={k.label} className="flex justify-between border-b border-slate-200 py-1"><dt>{k.label}</dt><dd className="num">{formatNumber(k.value)}</dd></div>
          ))}
          {session.profile && <div className="flex justify-between border-b border-slate-200 py-1"><dt>Quality score</dt><dd className="num">{session.profile.quality.score}/100</dd></div>}
        </dl>
        <h2 className="mt-6 font-semibold text-indigo-600">Insights</h2>
        {result.insights.map((i) => {
          const chart = chartFor(i.result_id);
          return (
            <section key={i.result_id} className="mt-4">
              <h3 className="text-sm font-semibold">{i.title}</h3>
              <p className="text-sm leading-relaxed">{i.text}</p>
              {chart && images[chart.id] && <img src={images[chart.id]} alt={chart.title} className="mt-2 w-full rounded border border-slate-200" />}
            </section>
          );
        })}
        {asked.length > 0 && <h2 className="mt-6 font-semibold text-indigo-600">Questions asked</h2>}
        {asked.map(([q, a], i) => (
          <section key={i} className="mt-3"><h3 className="text-sm font-semibold">{q}</h3><p className="text-sm">{a}</p></section>
        ))}
        <p className="mt-8 text-xs text-slate-500">All figures were computed with pandas from the uploaded file.</p>
      </article>
    </Dialog>
  );
}
