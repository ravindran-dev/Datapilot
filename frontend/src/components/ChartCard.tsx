import { Code2, Download, Maximize2, Table2 } from "lucide-react";
import { useState } from "react";
import EChart from "@/charts/EChart";
import { chartPng } from "@/charts/option";
import type { Chart, ChartType } from "@/lib/types";
import { cn, useDark } from "@/lib/utils";
import { Code, DataTable } from "./bits";
import { Button } from "./ui/button";
import { Card } from "./ui/card";
import { Dialog } from "./ui/dialog";

const NAMES: Record<ChartType, string> = {
  bar: "Columns", hbar: "Bars", stacked: "Stacked", line: "Line", area: "Area", donut: "Donut",
  histogram: "Histogram", scatter: "Scatter", heatmap: "Heatmap", box: "Box plot",
};

export default function ChartCard({ chart, type, onType, compact, className }: {
  chart: Chart; type?: ChartType; onType?: (t: ChartType) => void; compact?: boolean; className?: string;
}) {
  const [local, setLocal] = useState(chart.type);
  const [table, setTable] = useState(false);
  const [big, setBig] = useState(false);
  const [code, setCode] = useState(false);
  const dark = useDark();
  const current = type ?? local;
  const change = onType ?? setLocal;

  const download = () => {
    const a = document.createElement("a");
    a.href = chartPng(chart, current, dark);
    a.download = `${chart.title.replace(/[^\w-]+/g, "_")}.png`;
    a.click();
  };

  const controls = (inDialog: boolean) => (
    <div className="flex shrink-0 items-center gap-1">
      {chart.options.length > 1 && (
        <select aria-label="Chart type" value={current} onChange={(e) => change(e.target.value as ChartType)}
          className="h-7 rounded-lg border border-line bg-card px-1.5 text-xs">
          {chart.options.map((o) => <option key={o} value={o}>{NAMES[o]}</option>)}
        </select>
      )}
      <Button variant="ghost" size="iconSm" aria-label="Show data table" aria-pressed={table} title="Data table"
        onClick={() => setTable(!table)} className={cn(table && "bg-raised text-text")}><Table2 /></Button>
      {chart.code && !inDialog && (
        <Button variant="ghost" size="iconSm" aria-label="How was this computed?" aria-pressed={code} title="How was this computed?"
          onClick={() => setCode(!code)} className={cn(code && "bg-raised text-text")}><Code2 /></Button>
      )}
      <Button variant="ghost" size="iconSm" aria-label="Download chart as PNG" title="Download PNG" onClick={download}><Download /></Button>
      {!inDialog && <Button variant="ghost" size="iconSm" aria-label="Expand chart" title="Expand" onClick={() => setBig(true)}><Maximize2 /></Button>}
    </div>
  );

  const body = (height: string) => table
    ? <DataTable columns={chart.table.columns} rows={chart.table.rows} className={height} />
    : <EChart chart={chart} type={current} className={cn("w-full", height)} />;

  return (
    <Card className={cn("flex min-w-0 flex-col gap-3 p-4", compact && "p-3", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="min-w-32 flex-1 text-sm font-medium">{chart.title}</h3>
        {controls(false)}
      </div>
      {body(compact ? "h-52" : "h-64")}
      {code && chart.code && <Code code={chart.code} title="The pandas code that gives these numbers" />}
      {!compact && chart.notes.map((n) => <p key={n} className="text-xs text-muted">{n}</p>)}
      <Dialog open={big} onClose={() => setBig(false)} title={chart.title} description={chart.notes.join(" ") || "Expanded chart"}>
        <div className="mb-3 flex justify-end">{controls(true)}</div>
        {body("h-[60vh]")}
      </Dialog>
    </Card>
  );
}
