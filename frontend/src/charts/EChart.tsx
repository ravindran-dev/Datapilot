import * as echarts from "echarts";
import { useEffect, useRef } from "react";
import type { Chart, ChartType } from "@/lib/types";
import { useDark } from "@/lib/utils";
import { chartOption } from "./option";

export default function EChart({ chart, type, className }: { chart: Chart; type: ChartType; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const dark = useDark();
  useEffect(() => {
    const instance = echarts.init(ref.current!);
    instance.setOption(chartOption(chart, type, dark));
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(ref.current!);
    return () => { observer.disconnect(); instance.dispose(); };
  }, [chart, type, dark]);
  return <div ref={ref} className={className} role="img" aria-label={`${chart.title}. A table view is available.`} />;
}
