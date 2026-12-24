import * as echarts from "echarts";
import type { Chart, ChartType } from "@/lib/types";
import { compactNumber, formatNumber, pretty } from "@/lib/utils";

// Categorical colours in a fixed order, checked for colour-blind separation on both surfaces.
const THEME = {
  dark: { series: ["#7b7ff5", "#e76624", "#00a888", "#d28e05", "#e24d8b"], text: "#e8ecf6", muted: "#9aa6c0", grid: "#1f2b45", card: "#111a2e", mid: "#2a3550" },
  light: { series: ["#5457e5", "#f47230", "#00b894", "#f2a600", "#ee7fac"], text: "#0f172a", muted: "#566179", grid: "#e8ebf2", card: "#ffffff", mid: "#eef0f4" },
};
const SANS = "Inter Variable, sans-serif";
const MONO = "JetBrains Mono Variable, monospace";
const esc = (s: unknown) => echarts.format.encodeHTML(String(s)); // tooltips are HTML; labels come from user files
const value = (v: unknown) => (typeof v === "number" ? formatNumber(v) : "–");

export function chartOption(chart: Chart, type: ChartType, dark: boolean): echarts.EChartsOption {
  const t = dark ? THEME.dark : THEME.light;
  const series = chart.series ?? [];
  const many = series.length > 1;
  const base = {
    color: t.series,
    backgroundColor: "transparent",
    textStyle: { fontFamily: SANS, color: t.muted },
    animationDuration: 500,
    aria: { enabled: true },
  };
  const tooltip = {
    backgroundColor: t.card, borderColor: t.grid, borderWidth: 1, confine: true,
    textStyle: { color: t.text, fontFamily: SANS, fontSize: 12 },
  };
  const axisText = { color: t.muted, fontSize: 11, hideOverlap: true };
  const valueAxis = {
    type: "value" as const,
    axisLabel: { ...axisText, fontFamily: MONO, formatter: (v: number) => compactNumber(v) },
    splitLine: { lineStyle: { color: t.grid } },
  };
  const categoryAxis = (data: string[]) => ({
    type: "category" as const, data, axisLine: { lineStyle: { color: t.grid } }, axisTick: { show: false },
    axisLabel: { ...axisText, width: 110, overflow: "truncate" as const },
  });
  const legend = many ? { top: 0, type: "scroll" as const, icon: "roundRect", itemWidth: 10, itemHeight: 10, textStyle: { color: t.muted } } : undefined;
  const grid = { left: 8, right: 16, top: many ? 34 : 14, bottom: 6, containLabel: true };

  if (type === "donut") {
    return {
      ...base,
      tooltip: { ...tooltip, trigger: "item", formatter: (p: any) => `${esc(p.name)}<br/><b>${value(p.value)}</b> (${p.percent}%)` },
      legend: { bottom: 0, type: "scroll", icon: "roundRect", itemWidth: 10, itemHeight: 10, textStyle: { color: t.muted } },
      series: [{
        type: "pie", radius: ["52%", "74%"], center: ["50%", "45%"],
        itemStyle: { borderColor: t.card, borderWidth: 2, borderRadius: 4 },
        label: { color: t.text, formatter: "{d}%", fontFamily: MONO },
        data: chart.categories!.map((name, i) => ({ name, value: series[0].data[i] ?? 0 })),
      }],
    };
  }
  if (type === "scatter") {
    const axis = (name: string, gap: number) => ({ ...valueAxis, scale: true, name, nameLocation: "middle" as const, nameGap: gap, nameTextStyle: { color: t.muted } });
    return {
      ...base,
      grid: { left: 24, right: 18, top: 14, bottom: 28, containLabel: true },
      tooltip: { ...tooltip, formatter: (p: any) => `${esc(chart.x_name)}: <b>${value(p.value[0])}</b><br/>${esc(chart.y_name)}: <b>${value(p.value[1])}</b>` },
      xAxis: axis(chart.x_name!, 28), yAxis: axis(chart.y_name!, 44),
      series: [{ type: "scatter", data: chart.points as number[][], symbolSize: 8, itemStyle: { opacity: 0.65 } }],
    };
  }
  if (type === "heatmap") {
    const names = chart.categories!;
    return {
      ...base,
      grid: { left: 8, right: 12, top: 8, bottom: 46, containLabel: true },
      tooltip: { ...tooltip, formatter: (p: any) => `${esc(names[p.value[0]])} × ${esc(names[p.value[1]])}<br/>r = <b>${p.value[2]}</b>` },
      xAxis: { ...categoryAxis(names), axisLabel: { ...axisText, rotate: 30, interval: 0, hideOverlap: false } },
      yAxis: { ...categoryAxis(names), inverse: true },
      visualMap: {
        min: -1, max: 1, orient: "horizontal", left: "center", bottom: 0, itemHeight: 120, itemWidth: 10, precision: 1,
        text: ["+1", "−1"], textStyle: { color: t.muted }, inRange: { color: [t.series[1], t.mid, t.series[0]] },
      },
      series: [{
        type: "heatmap", data: [...chart.cells!, ...names.map((_, i) => [i, i, 1])],
        itemStyle: { borderColor: t.card, borderWidth: 2, borderRadius: 4 },
        label: { show: names.length <= 8, color: t.text, fontFamily: MONO, fontSize: 10, formatter: (p: any) => p.value[2].toFixed(2) },
      }],
    };
  }
  if (type === "box") {
    const labels = ["Lower whisker", "25th percentile", "Median", "75th percentile", "Upper whisker"];
    return {
      ...base,
      grid: { left: 8, right: 20, top: 8, bottom: 6, containLabel: true },
      tooltip: {
        ...tooltip,
        formatter: (p: any) => p.seriesType === "scatter" ? `Outlier: <b>${value(p.value[0])}</b>`
          : labels.map((l, i) => `${l}: <b>${value(chart.box![i])}</b>`).join("<br/>"),
      },
      xAxis: { ...valueAxis, scale: true },
      yAxis: categoryAxis([chart.x_name!]),
      series: [
        { type: "boxplot", data: [chart.box!], itemStyle: { color: t.mid, borderColor: t.series[0], borderWidth: 2 }, boxWidth: [20, 60] },
        { type: "scatter", data: (chart.points as number[]).map((v) => [v, chart.x_name!]), symbolSize: 9, itemStyle: { color: t.series[1], borderColor: t.card, borderWidth: 2 } },
      ],
    };
  }

  const horizontal = type === "hbar";
  const lineLike = type === "line" || type === "area";
  const categories = categoryAxis(chart.categories ?? []);
  return {
    ...base,
    legend,
    grid,
    tooltip: {
      ...tooltip, trigger: "axis", axisPointer: { type: lineLike ? "line" : "shadow", lineStyle: { color: t.muted } },
      formatter: (items: any) => `${esc(items[0].name)}<br/>` + items.map((p: any) => `${p.marker}${esc(pretty(p.seriesName))}: <b>${value(p.value)}</b>`).join("<br/>"),
    },
    xAxis: horizontal ? valueAxis : { ...categories, boundaryGap: !lineLike },
    yAxis: horizontal ? { ...categories, inverse: true } : valueAxis,
    series: series.map((s) => lineLike
      ? { name: s.name, type: "line" as const, data: s.data, smooth: 0.2, lineStyle: { width: 2 }, symbol: "circle", symbolSize: 8, showSymbol: s.data.length <= 24, areaStyle: type === "area" ? { opacity: many ? 0.08 : 0.18 } : undefined }
      : {
          name: s.name, type: "bar" as const, data: s.data, stack: type === "stacked" ? "all" : undefined,
          barMaxWidth: 34, barGap: "8%", barCategoryGap: type === "histogram" ? "4%" : "28%",
          itemStyle: { borderRadius: type === "stacked" ? 0 : horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0], borderColor: t.card, borderWidth: type === "stacked" ? 1 : 0 },
        }),
  };
}

/** Draw a chart off screen and return it as a PNG data URL (for downloads and the PDF). */
export function chartPng(chart: Chart, type: ChartType, dark: boolean, width = 900, height = 420): string {
  const node = document.createElement("div");
  node.style.cssText = `position:fixed;left:-10000px;top:0;width:${width}px;height:${height}px`;
  document.body.appendChild(node);
  const instance = echarts.init(node);
  instance.setOption({ ...chartOption(chart, type, dark), animation: false });
  const url = instance.getDataURL({ type: "png", pixelRatio: 2, backgroundColor: dark ? THEME.dark.card : THEME.light.card });
  instance.dispose();
  node.remove();
  return url;
}
