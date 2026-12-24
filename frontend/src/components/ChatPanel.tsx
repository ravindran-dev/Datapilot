import { motion } from "framer-motion";
import { ArrowUp, Loader2 } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import type { Message } from "@/lib/types";
import { Code, DataTable, ErrorBox } from "./bits";
import ChartCard from "./ChartCard";
import { Button } from "./ui/button";

export interface Pending { question: string; text: string; step: string }

export default function ChatPanel({ messages, pending, error, onRetry, onAsk, suggestions, disabled }: {
  messages: Message[]; pending: Pending | null; error: string; onRetry: () => void;
  onAsk: (q: string) => void; suggestions: string[]; disabled: boolean;
}) {
  const [draft, setDraft] = useState("");
  const list = useRef<HTMLDivElement>(null);
  useEffect(() => { list.current?.scrollTo({ top: list.current.scrollHeight, behavior: "smooth" }); }, [messages.length, pending?.text, error]);
  const busy = disabled || !!pending;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const q = draft.trim();
    if (!q || busy) return;
    setDraft("");
    onAsk(q);
  };

  const bubble = "max-w-[92%] rounded-xl px-3.5 py-2.5 text-sm leading-relaxed whitespace-pre-wrap break-words";
  const user = (text: string) => <p className={`${bubble} ml-auto w-fit border border-accent/30 bg-accent/15`}>{text}</p>;

  return (
    <section aria-label="Chat about your data" className="flex h-full min-h-0 flex-col">
      <h2 className="border-b border-line px-4 py-3 text-sm font-semibold">Ask your data</h2>
      <div ref={list} className="scroll min-h-0 flex-1 space-y-3 overflow-y-auto p-4" aria-live="polite">
        {!messages.length && !pending && (
          <p className="text-sm text-muted">Ask a question in plain English. Every number in the answer is computed from your file.</p>
        )}
        {messages.map((m, i) => m.role === "user" ? <div key={i}>{user(m.content)}</div> : (
          <motion.div key={i} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="space-y-2">
            <p className={`${bubble} w-fit bg-raised`}>{m.content}</p>
            {m.tables?.map((t) => <DataTable key={t.title} columns={t.columns} rows={t.rows} />)}
            {m.charts?.map((c) => <ChartCard key={c.id} chart={c} compact />)}
            {!!m.code?.length && (
              <details className="text-xs">
                <summary className="w-fit rounded text-muted hover:text-text">How was this computed?</summary>
                <div className="mt-2 space-y-2">{m.code.map((c, j) => <Code key={j} code={c.code} title={c.title} />)}</div>
              </details>
            )}
          </motion.div>
        ))}
        {pending && (
          <div className="space-y-3">
            {user(pending.question)}
            {pending.text
              ? <p className={`${bubble} w-fit bg-raised`}>{pending.text}</p>
              : <p className="flex items-center gap-2 text-sm text-muted"><Loader2 className="size-4 animate-spin" />{pending.step}</p>}
          </div>
        )}
        {error && <ErrorBox message={error} onRetry={onRetry} />}
      </div>
      <div className="border-t border-line p-3">
        <div className="scroll mb-2 flex max-h-36 flex-wrap gap-1.5 overflow-y-auto" aria-label="Suggested questions">
          {suggestions.map((s) => (
            <button key={s} type="button" disabled={busy} onClick={() => onAsk(s)}
              className="rounded-full border border-line px-2.5 py-1 text-left text-xs text-muted transition-colors hover:border-accent hover:text-text disabled:opacity-50">
              {s}
            </button>
          ))}
        </div>
        <form onSubmit={submit} className="flex items-center gap-2">
          <input value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={500} aria-label="Your question"
            placeholder={disabled ? "Waiting for the analysis…" : "Type a question…"}
            className="h-10 min-w-0 flex-1 rounded-xl border border-line bg-bg px-3 text-sm placeholder:text-muted/70" />
          <Button type="submit" variant="primary" size="icon" disabled={busy || !draft.trim()} aria-label="Send question"><ArrowUp /></Button>
        </form>
      </div>
    </section>
  );
}
