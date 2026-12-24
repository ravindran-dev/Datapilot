import type { ColumnDetail, Sample, Session, Status, StreamEvent } from "./types";

export class ApiError extends Error {
  constructor(message: string, public status = 0) { super(message); }
}

async function send(url: string, init?: RequestInit): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(url, init);
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError("Can't reach the DataPilot server. Check that it is still running, then retry.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : "The server couldn't complete that request.";
    throw new ApiError(detail, res.status);
  }
  return res;
}
const get = <T>(url: string, init?: RequestInit) => send(url, init).then((r) => r.json() as Promise<T>);
const json = (body: unknown): RequestInit => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  status: () => get<Status>("/api/status"),
  samples: () => get<Sample[]>("/api/samples"),
  useSample: (key: string) => get<{ id: string }>(`/api/sessions/sample/${key}`, { method: "POST" }),
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return get<{ id: string }>("/api/sessions", { method: "POST", body: form });
  },
  session: (id: string) => get<Session>(`/api/sessions/${id}`),
  column: (id: string, name: string) => get<ColumnDetail>(`/api/sessions/${id}/column?name=${encodeURIComponent(name)}`),
  clean: (id: string, options: { remove_duplicates: boolean; fill_missing: boolean }) =>
    get<{ id: string; changes: string[] }>(`/api/sessions/${id}/clean`, json(options)),
  report: (id: string, images: Record<string, string>) => send(`/api/sessions/${id}/report`, json({ images })).then((r) => r.blob()),
};

/** POST and read the server-sent events as they arrive. */
export async function stream(url: string, body: unknown, onEvent: (e: StreamEvent) => void, signal?: AbortSignal) {
  const res = await send(url, { ...json(body), signal });
  const reader = res.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "", finished = false;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    const parts = buffer.split("\n\n");
    buffer = parts.pop()!;
    for (const part of parts) {
      if (!part.startsWith("data: ")) continue;
      const event = JSON.parse(part.slice(6)) as StreamEvent;
      if (event.type === "error") throw new ApiError(event.message);
      if (event.type === "done") finished = true;
      onEvent(event);
    }
  }
  if (!finished) throw new ApiError("The connection closed before the agents finished. Please retry.");
}
