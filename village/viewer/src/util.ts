export const fmtCost = (x: number | null | undefined) =>
  x == null ? "–" : x < 0.01 ? `$${x.toFixed(4)}` : x < 10 ? `$${x.toFixed(3)}` : `$${x.toFixed(2)}`;

export const fmtInt = (x: number | null | undefined) => (x == null ? "–" : x.toLocaleString("en-US"));

export function fmtAgo(t: number | null | undefined) {
  if (!t) return "–";
  const s = Date.now() / 1000 - t;
  if (s < 0) return "just now";
  if (s < 60) return `${Math.round(s)}s ago`;
  if (s < 3600) return `${Math.round(s / 60)}m ago`;
  if (s < 86400) return `${Math.round(s / 3600)}h ago`;
  return new Date(t * 1000).toLocaleDateString();
}
export const fmtTime = (t: number) => new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });

export function shortModel(m: string | undefined) {
  if (!m) return "?";
  const s = m.split("/").pop()!;
  return s.replace(/^claude-/, "");
}

export const clamp = (x: number, a: number, b: number) => Math.max(a, Math.min(b, x));

export function rolling(values: (number | null)[], w: number): (number | null)[] {
  if (w <= 1) return values;
  const out: (number | null)[] = [];
  for (let i = 0; i < values.length; i++) {
    let s = 0, n = 0;
    for (let k = Math.max(0, i - w + 1); k <= i; k++) {
      const v = values[k];
      if (v != null && !Number.isNaN(v)) { s += v; n++; }
    }
    out.push(n ? s / n : null);
  }
  return out;
}

// --- hash routing ---------------------------------------------------------------
export interface Route { page: "runs" | "run" | "compare"; id?: string; params: URLSearchParams }
export function parseHash(h: string): Route {
  const raw = h.replace(/^#\/?/, "");
  const [path, q] = raw.split("?");
  const params = new URLSearchParams(q ?? "");
  const parts = path.split("/").filter(Boolean);
  if (parts[0] === "run" && parts[1]) return { page: "run", id: decodeURIComponent(parts[1]), params };
  if (parts[0] === "compare") return { page: "compare", params };
  return { page: "runs", params };
}
export const runHref = (id: string, round?: number) => `#/run/${encodeURIComponent(id)}${round != null ? `?r=${round}` : ""}`;
export const compareHref = (ids: string[]) => `#/compare?ids=${ids.map(encodeURIComponent).join(",")}`;
