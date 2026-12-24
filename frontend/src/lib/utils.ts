import { clsx, type ClassValue } from "clsx";
import { useSyncExternalStore } from "react";
import { twMerge } from "tailwind-merge";

export const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs));

export const formatNumber = (v: number) => v.toLocaleString("en-US", { maximumFractionDigits: 2 });
export const compactNumber = (v: number) =>
  Math.abs(v) >= 100_000 ? v.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 2 }) : formatNumber(v);
export const formatCell = (v: unknown) => (v === null || v === undefined ? "–" : typeof v === "number" ? formatNumber(v) : String(v));
const UNITS: Record<string, string> = { pct: "(%)", c: "(°C)", mm: "(mm)", kmh: "(km/h)" };
export const pretty = (s: string) => {
  const words = s.split("_");
  const unit = words.length > 1 ? UNITS[words[words.length - 1]] : undefined;
  return (unit ? [...words.slice(0, -1), unit] : words).join(" ");
};

// ---- theme ----
const listeners = new Set<() => void>();
const isDark = () => document.documentElement.classList.contains("dark");
export function toggleTheme() {
  const dark = !isDark();
  document.documentElement.classList.toggle("dark", dark);
  try { localStorage.setItem("theme", dark ? "dark" : "light"); } catch { /* private mode */ }
  listeners.forEach((l) => l());
}
export const useDark = () =>
  useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, isDark);
