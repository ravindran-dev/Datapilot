export interface Column {
  name: string; kind: "numeric" | "datetime" | "category" | "boolean" | "id" | "text";
  missing: number; missing_pct: number; unique: number; outliers: number;
}
export interface Profile {
  rows: number; column_count: number; columns: Column[]; missing_cells: number; duplicate_rows: number; outlier_values: number;
  quality: { score: number; completeness: number; uniqueness: number; consistency: number };
}
export interface Kpi { label: string; value: number; hint: string }
export type ChartType = "bar" | "hbar" | "stacked" | "line" | "area" | "donut" | "histogram" | "scatter" | "heatmap" | "box";
export type Row = Record<string, string | number | null>;
export interface Chart {
  id: string; result_id: string; title: string; type: ChartType; options: ChartType[]; notes: string[];
  table: { columns: string[]; rows: Row[] };
  categories?: string[]; series?: { name: string; data: (number | null)[] }[];
  x_name?: string; y_name?: string; code?: string; points?: number[][] | number[]; cells?: number[][]; box?: number[];
}
export interface Insight { result_id: string; title: string; text: string }
export interface Table { title: string; columns: string[]; rows: Row[] }
export interface Result {
  text: string; insights: Insight[]; charts: Chart[]; notes: string[]; tables: Table[]; answered: boolean;
}
export interface TraceEvent {
  type: "agent" | "tool" | "notice"; agent?: string; tool?: string; status?: "running" | "done" | "retry" | "error";
  detail?: string; message?: string; inputs?: Record<string, unknown>; ms?: number; attempt?: number; ok?: boolean;
}
export type StreamEvent =
  | TraceEvent
  | { type: "profile"; profile: Profile; kpis: Kpi[] }
  | { type: "token"; text: string }
  | ({ type: "final" } & Result)
  | { type: "done" }
  | { type: "error"; message: string };
export interface Message {
  role: "user" | "assistant"; content: string; code?: { title: string; code: string }[]; charts?: Chart[]; tables?: Table[]; notes?: string[]; trace?: TraceEvent[];
}
export interface Session {
  id: string; name: string; profile: Profile | null; kpis: Kpi[] | null; overview: Result | null;
  trace: TraceEvent[]; messages: Message[]; preview: { columns: string[]; rows: (string | null)[][] }; suggestions: string[];
}
export interface ColumnDetail {
  info: Column & { stats?: Record<string, string | number> }; chart: Chart | null; note: string;
}
export interface Status { mode: "llm" | "offline"; provider: string; model: string; fallback: string | null; note: string | null }
export interface Sample { key: string; name: string; description: string; rows: number }
