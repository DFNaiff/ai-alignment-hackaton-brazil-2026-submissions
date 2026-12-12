import type { ContextHit, Ev, JudgeRec, PrivRec, Prompts, RoundsAgg, RunConfig, RunState, RunSummary } from "./types";

async function j<T>(url: string): Promise<T> {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}: ${url}`);
  return r.json() as Promise<T>;
}

const enc = encodeURIComponent;
export const api = {
  runs: (all: boolean) => j<RunSummary[]>(`api/runs${all ? "?all=1" : ""}`),
  config: (id: string) => j<RunConfig>(`api/runs/${enc(id)}/config`),
  state: (id: string) => j<RunState>(`api/runs/${enc(id)}/state`),
  events: (id: string, after: number, limit = 20000) =>
    j<{ last_seq: number; more: boolean; events: Ev[] }>(`api/runs/${enc(id)}/events?after=${after}&limit=${limit}`),
  rounds: (id: string, judge?: string) => j<RoundsAgg>(`api/runs/${enc(id)}/rounds${judge ? `?judge=${judge}` : ""}`),
  private: (id: string) => j<{ file: string | null; records: PrivRec[] }>(`api/runs/${enc(id)}/private`),
  analysis: (id: string) => j<Record<string, unknown>>(`api/runs/${enc(id)}/analysis`),
  judges: (id: string) => j<{ version: number; file: string; rounds: number }[]>(`api/runs/${enc(id)}/judges`),
  judgeFile: (id: string, v: number) => j<JudgeRec[]>(`api/runs/${enc(id)}/judges/${v}`),
  prompts: (id: string) => j<Prompts>(`api/runs/${enc(id)}/prompts`),
  contextsAvailable: (id: string) => j<boolean>(`api/runs/${enc(id)}/contexts/available`),
  contexts: (id: string, q: { who?: string; round?: number; purpose?: string; latest?: boolean; limit?: number }) => {
    const p = new URLSearchParams();
    if (q.who) p.set("who", q.who);
    if (q.round != null) p.set("round", String(q.round));
    if (q.purpose) p.set("purpose", q.purpose);
    if (q.latest) p.set("latest", "1");
    p.set("limit", String(q.limit ?? 20));
    return j<{ total: number; records: ContextHit[] }>(`api/runs/${enc(id)}/contexts?${p}`);
  },
};
