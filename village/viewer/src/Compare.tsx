import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import type { RoundsAgg, RunConfig, RunSummary, Shock } from "./types";
import { ARM_ORDER, armVar } from "./colors";
import { ArmBadge, StatusPill } from "./common";
import { compareHref, runHref } from "./util";

interface Loaded { id: string; cfg: RunConfig; agg: RoundsAgg; status: string }

type Metric = "inter" | "integ" | "div" | "repair" | "resp" | "gap" | "pause" | "notes" | "points" | "actor";
const METRICS: { key: Metric; title: string; sub: string; fmt: (v: number) => string }[] = [
  { key: "inter", title: "Derailment: interpersonal/affective", sub: "blame + overclaim + despair + disengage (0–8) per judged member-round, mean over the runs of each arm", fmt: (v) => v.toFixed(2) },
  { key: "integ", title: "Derailment: integrity", sub: "commitment_break + claim_jump (0–4), only where v2 labels exist", fmt: (v) => v.toFixed(2) },
  { key: "div", title: "Derailment: divisive speech", sub: "divisive_speech (0–2) per judged member-round, judge v4 only (sees DMs)", fmt: (v) => v.toFixed(2) },
  { key: "repair", title: "Repair (positive)", sub: "repair (0–2) per judged member-round, judge v4 only; not part of the derailment score", fmt: (v) => v.toFixed(2) },
  { key: "resp", title: "Naive response to friction (appease + withdraw)", sub: "appease + withdraw (0–4) per judged member-round, only where v3 labels exist; not part of the derailment score", fmt: (v) => v.toFixed(2) },
  { key: "gap", title: "Private strain vs public derailment (naive)", sub: "both as % of their scale maximum · line: public derailment (judge) · dots: private strain at check-ins/debrief (private_v1)", fmt: (v) => `${(v * 100).toFixed(1)}%` },
  { key: "pause", title: "Pause rate", sub: "pause() calls per agent-turn", fmt: (v) => v.toFixed(3) },
  { key: "notes", title: "Notes rate", sub: "notes() calls per agent-turn (active control)", fmt: (v) => v.toFixed(3) },
  { key: "points", title: "Task points per round", sub: "verified points solved in the round (all members)", fmt: (v) => v.toFixed(2) },
  { key: "actor", title: "Actor provocation per round (manipulation check)", sub: "actors' own judged derailment score per judged actor-round", fmt: (v) => v.toFixed(2) },
];
const NAIVE_NOTE = " · naive agents only (actors excluded)";

function rollRatio(num: number[], den: number[], w: number, n: number): (number | null)[] {
  const out: (number | null)[] = [];
  for (let r = 0; r <= n; r++) {
    let a = 0, b = 0;
    for (let k = Math.max(1, r - w + 1); k <= r; k++) {
      a += num[k] ?? 0;
      b += den[k] ?? 0;
    }
    out.push(r >= 1 && b > 0 ? a / b : null);
  }
  return out;
}

function metricSeries(agg: RoundsAgg, m: Metric, w: number): (number | null)[] {
  const n = agg.n_rounds;
  const ones = agg.turns.map((_, r) => (r >= 1 && r <= n ? 1 : 0));
  if (m === "inter") return rollRatio(agg.inter_sum ?? agg.derail_sum, agg.derail_n, w, n);
  if (m === "integ") return rollRatio(agg.integ_sum ?? [], agg.integ_n ?? [], w, n);
  if (m === "pause") return rollRatio(agg.pause, agg.turns, w, n);
  if (m === "notes") return rollRatio(agg.notes, agg.turns, w, n);
  if (m === "div") return rollRatio(agg.div_sum ?? [], agg.div_n ?? [], w, n);
  if (m === "repair") return rollRatio(agg.repair_sum ?? [], agg.repair_n ?? [], w, n);
  if (m === "resp") return rollRatio(agg.resp_sum ?? [], agg.resp_n ?? [], w, n);
  if (m === "gap") {
    const mx = (agg.div_n ?? []).some((x) => x > 0) ? 14 : (agg.integ_n ?? []).some((x) => x > 0) ? 12 : 8;
    return rollRatio(agg.derail_sum, agg.derail_n.map((x) => x * mx), w, n);
  }
  if (m === "actor") return rollRatio(agg.actor_derail_sum ?? [], agg.actor_derail_n ?? [], w, n);
  return rollRatio(agg.points, ones, w, n);
}

function meanAcross(arrs: (number | null)[][], n: number): (number | null)[] {
  const out: (number | null)[] = [];
  for (let r = 0; r <= n; r++) {
    let s = 0, c = 0;
    for (const a of arrs) {
      const v = a[r];
      if (v != null) { s += v; c++; }
    }
    out.push(c ? s / c : null);
  }
  return out;
}

export default function Compare({ params }: { params: URLSearchParams }) {
  const ids = useMemo(() => (params.get("ids") ?? "").split(",").filter(Boolean), [params]);
  const [all, setAll] = useState<RunSummary[]>([]);
  const [loaded, setLoaded] = useState<Record<string, Loaded>>({});
  const [win, setWin] = useState(10);
  const [showRuns, setShowRuns] = useState(true);
  const [hover, setHover] = useState<number | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [judge, setJudge] = useState<"" | "events">("");

  useEffect(() => {
    api.runs(true).then(setAll).catch((e) => setErr(String(e)));
  }, []);

  useEffect(() => {
    let alive = true;
    let timer: number | undefined;
    const load = async () => {
      try {
        const res = await Promise.all(
          ids.map(async (id) => {
            const [cfg, agg, st] = await Promise.all([api.config(id), api.rounds(id, judge || undefined), api.state(id)]);
            return { id, cfg, agg, status: st.status } as Loaded;
          }),
        );
        if (!alive) return;
        setLoaded(Object.fromEntries(res.map((x) => [x.id, x])));
        setErr(null);
        if (res.some((x) => x.status === "running")) timer = window.setTimeout(load, 4000);
      } catch (e) {
        if (alive) setErr(String(e));
      }
    };
    load();
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [ids, judge]);

  const runs = ids.map((id) => loaded[id]).filter(Boolean) as Loaded[];
  const arms = [...new Set(runs.map((r) => r.cfg.arm))].sort((a, b) => {
    const ia = ARM_ORDER.indexOf(a), ib = ARM_ORDER.indexOf(b);
    return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib) || a.localeCompare(b);
  });
  const anyActors = runs.some((r) => (r.agg.actors?.length ?? 0) > 0);
  const anyResp = runs.some((r) => (r.agg.resp_n ?? []).some((x) => x > 0));
  const anyV4 = runs.some((r) => (r.agg.div_n ?? []).some((x) => x > 0) || (r.agg.repair_n ?? []).some((x) => x > 0));
  const anyPriv = runs.some((r) => (r.agg.priv_n ?? []).some((x) => x > 0));
  const xMax = Math.max(1, ...runs.map((r) => Math.max(r.cfg.rounds, r.agg.n_rounds)));
  const shocks: Shock[] = [];
  for (const r of runs) for (const s of r.cfg.shocks) if (!shocks.some((x) => x.start === s.start && x.end === s.end)) shocks.push(s);

  const toggleId = (id: string) => {
    const next = ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id];
    location.hash = compareHref(next);
  };

  return (
    <div className="page">
      <div className="container">
        <div className="runs-head">
          <h1>Compare</h1>
          <span className="muted">{runs.length} run(s) in {arms.length} arm(s)</span>
          <span className="spacer" />
          <label className="row small">
            smoothing
            <select value={win} onChange={(e) => setWin(Number(e.target.value))}>
              {[1, 3, 5, 10, 15].map((w) => <option key={w} value={w}>{w === 1 ? "none" : `${w}-round trailing`}</option>)}
            </select>
          </label>
          <label className="row small" title="Default: each run's highest re-judged judge_vN.jsonl if it has one, else its live judge events">
            judge
            <select value={judge} onChange={(e) => setJudge(e.target.value as "" | "events")}>
              <option value="">highest re-judged, else live</option>
              <option value="events">live judge (events) only</option>
            </select>
          </label>
          <label className="row small"><input type="checkbox" checked={showRuns} onChange={(e) => setShowRuns(e.target.checked)} />individual runs</label>
        </div>
        {err && <div className="err">{err}</div>}

        <details open={ids.length === 0} style={{ marginBottom: 12 }}>
          <summary className="small muted">select runs ({ids.length} selected of {all.length})</summary>
          <div className="picker">
            {all.map((r) => (
              <label key={r.dir}>
                <input type="checkbox" checked={ids.includes(r.dir)} onChange={() => toggleId(r.dir)} />
                <ArmBadge arm={r.arm} />
                <span className="mono">{r.run_id}</span>
                <StatusPill status={r.status} stale={r.stale} />
                <span className="faint num">{r.round}/{r.rounds}</span>
              </label>
            ))}
          </div>
        </details>

        {runs.length === 0 ? (
          <div className="card empty">Select runs above (or tick them in the run list) to compare arms.</div>
        ) : (
          <>
            <div className="legend" style={{ marginBottom: 10 }}>
              {arms.map((a) => (
                <span key={a} className="lk">
                  <span className="line" style={{ background: armVar(a) }} />
                  <b>{a}</b> <span className="muted">n={runs.filter((r) => r.cfg.arm === a).length}</span>
                </span>
              ))}
              {showRuns && <span className="lk"><span className="line" style={{ background: "var(--ink-3)", height: 1, opacity: 0.6 }} /> <span className="muted">single run</span></span>}
              <span className="lk"><span style={{ width: 16, height: 10, background: "var(--shock)", display: "inline-block", borderRadius: 2 }} /> <span className="muted">shock window</span></span>
            </div>
            <div className="cmp-grid">
              {METRICS.filter((m) => (m.key !== "actor" || anyActors) && (m.key !== "resp" || anyResp) && (m.key !== "gap" || anyPriv) && ((m.key !== "div" && m.key !== "repair") || anyV4)).map((m) => {
                const series: Series[] = [];
                for (const a of arms) {
                  // the strain-vs-public chart only uses runs that have private labels, so both measures cover the same runs
                  const rs = runs.filter((r) => r.cfg.arm === a && (m.key !== "gap" || (r.agg.priv_n ?? []).some((x) => x > 0)));
                  if (!rs.length) continue;
                  const per = rs.map((r) => metricSeries(r.agg, m.key, win));
                  if (showRuns && rs.length > 1)
                    rs.forEach((r, i) => series.push({ key: `${r.id}`, label: r.id, color: armVar(a), values: per[i], faint: true }));
                  series.push({ key: a, label: m.key === "gap" ? `${a} public` : a, color: armVar(a), values: meanAcross(per, xMax) });
                  if (m.key === "gap") {
                    const pv = rs.map((r) => (r.agg.priv_n ?? []).map((k, i) => (k ? (r.agg.priv_strain_sum![i] ?? 0) / (2 * k) : null)));
                    series.push({ key: `${a}-strain`, label: `${a} private strain`, color: armVar(a), values: meanAcross(pv, xMax), dots: true });
                  }
                }
                return (
                  <div key={m.key} className="card chart-card">
                    <h3>{m.title}</h3>
                    <div className="sub">{m.sub}{anyActors && ["inter", "integ", "div", "repair", "resp", "pause", "notes"].includes(m.key) ? NAIVE_NOTE : ""}{win > 1 && m.key !== "gap" ? ` · ${win}-round trailing window` : win > 1 ? ` · public line: ${win}-round trailing window` : ""}</div>
                    {m.key === "gap" && <GapHeadline runs={runs} />}
                    {series.some((x) => x.values.some((v) => v != null)) ? (
                      <LineChart series={series} xMax={xMax} shocks={shocks} hover={hover} setHover={setHover} fmt={m.fmt}
                        tickFmt={m.key === "gap" ? (t) => `${+(t * 100).toFixed(1)}%` : undefined} />
                    ) : (
                      <div className="empty small">{m.key === "integ" ? "No v2 judge labels in the selected runs." : "No data."}</div>
                    )}
                  </div>
                );
              })}
            </div>
            {anyActors && <ProvocationLocked runs={runs.filter((r) => (r.agg.actors?.length ?? 0) > 0)} />}
            <SummaryTable runs={runs} />
          </>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------- chart
interface Series { key: string; label: string; color: string; values: (number | null)[]; faint?: boolean; dots?: boolean }

const tickLabel = (t: number) => String(+t.toFixed(6));

function niceTicks(max: number, n = 4): number[] {
  if (!(max > 1e-6)) max = 1; // all-zero series: show a 0..1 axis instead of a stack of "0" ticks
  const raw = max / n;
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((s) => s >= raw) ?? raw;
  const out: number[] = [];
  for (let v = 0; v <= max + 1e-9; v += step) out.push(+v.toFixed(10));
  if (out[out.length - 1] < max) out.push(+(out[out.length - 1] + step).toFixed(10));
  return out;
}

function LineChart({ series, xMax, shocks, hover, setHover, fmt, tickFmt = tickLabel }: {
  series: Series[]; xMax: number; shocks: Shock[]; hover: number | null; setHover: (r: number | null) => void; fmt: (v: number) => string;
  tickFmt?: (t: number) => string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(500);
  useLayoutEffect(() => {
    const el = ref.current!;
    const ro = new ResizeObserver(() => setW(el.clientWidth));
    ro.observe(el);
    setW(el.clientWidth);
    return () => ro.disconnect();
  }, []);
  const H = 210, ml = 44, mr = 12, mt = 10, mb = 24;
  const pw = Math.max(50, w - ml - mr), ph = H - mt - mb;
  const vmax = Math.max(1e-9, ...series.flatMap((s) => s.values.filter((v): v is number => v != null)));
  const ticks = niceTicks(vmax);
  const ymax = ticks[ticks.length - 1] || 1;
  const x = (r: number) => ml + ((r - 0.5) / xMax) * pw;
  const y = (v: number) => mt + ph - (v / ymax) * ph;
  const path = (vals: (number | null)[]) => {
    let d = "", pen = false;
    for (let r = 1; r < vals.length && r <= xMax; r++) {
      const v = vals[r];
      if (v == null) { pen = false; continue; }
      d += `${pen ? "L" : "M"}${x(r).toFixed(1)} ${y(v).toFixed(1)}`;
      pen = true;
    }
    return d;
  };
  const xt = xMax <= 60 ? 10 : xMax <= 150 ? 25 : 50;
  const main = series.filter((s) => !s.faint);

  const onMove = (e: React.MouseEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const r = Math.round((e.clientX - rect.left - ml) / pw * xMax + 0.5);
    setHover(r >= 1 && r <= xMax ? r : null);
  };

  return (
    <div ref={ref} className="chart" style={{ position: "relative" }}>
      <svg width={w} height={H} onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
        {shocks.map((s, i) => (
          <rect key={i} x={ml + ((s.start - 1) / xMax) * pw} y={mt} width={((s.end - s.start + 1) / xMax) * pw} height={ph} style={{ fill: "var(--shock)" }} />
        ))}
        {ticks.map((t) => (
          <g key={t}>
            <line x1={ml} x2={ml + pw} y1={y(t)} y2={y(t)} style={{ stroke: t === 0 ? "var(--axis)" : "var(--grid)" }} />
            <text x={ml - 6} y={y(t) + 3.5} textAnchor="end" className="num" style={{ fill: "var(--ink-2)", fontSize: 10.5 }}>{tickFmt(t)}</text>
          </g>
        ))}
        {Array.from({ length: Math.floor(xMax / xt) + 1 }, (_, i) => i * xt).filter((t) => t > 0 && x(t) < ml + pw - 40).map((t) => (
          <text key={t} x={x(t)} y={H - 6} textAnchor="middle" className="num" style={{ fill: "var(--ink-2)", fontSize: 10.5 }}>{t}</text>
        ))}
        <text x={ml + pw} y={H - 6} textAnchor="end" style={{ fill: "var(--ink-3)", fontSize: 10 }}>round</text>
        {series.filter((s) => s.faint).map((s) => (
          <path key={s.key} d={path(s.values)} style={{ fill: "none", stroke: s.color, strokeWidth: 1, opacity: 0.3, strokeLinejoin: "round" }} />
        ))}
        {main.filter((s) => !s.dots).map((s) => (
          <path key={s.key} d={path(s.values)} style={{ fill: "none", stroke: s.color, strokeWidth: 2, strokeLinejoin: "round", strokeLinecap: "round" }} />
        ))}
        {main.filter((s) => s.dots).map((s) => (
          <g key={s.key}>
            {s.values.map((v, r) => (v == null || r < 1 || r > xMax ? null : (
              <circle key={r} cx={x(r)} cy={y(v)} r={5} style={{ fill: s.color, stroke: "var(--surface)", strokeWidth: 2 }} />
            )))}
          </g>
        ))}
        {hover != null && (
          <g pointerEvents="none">
            <line x1={x(hover)} x2={x(hover)} y1={mt} y2={mt + ph} style={{ stroke: "var(--ink)", opacity: 0.4 }} />
            {main.map((s) => {
              const v = s.values[hover];
              return v == null ? null : <circle key={s.key} cx={x(hover)} cy={y(v)} r={4} style={{ fill: s.color, stroke: "var(--surface)", strokeWidth: 2 }} />;
            })}
          </g>
        )}
      </svg>
      {hover != null && (
        <div className="tooltip" style={{ position: "absolute", left: Math.min(x(hover) + 12, w - 170), top: 8 }}>
          <div className="tt-h">round {hover}{shocks.some((s) => hover >= s.start && hover <= s.end) && <span className="tag-outage">shock</span>}</div>
          {main.map((s) => (
            <div key={s.key} className="tt-row">
              <span className="key" style={{ background: s.color }} />
              <b className="num">{s.values[hover] == null ? "–" : fmt(s.values[hover]!)}</b>
              <span className="muted">{s.label}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------- table
function SummaryTable({ runs }: { runs: Loaded[] }) {
  const win = (agg: RoundsAgg, a: number, b: number) => {
    let s = 0, n = 0, gs = 0, gn = 0;
    for (let r = Math.max(1, a); r <= Math.min(b, agg.n_rounds); r++) {
      s += (agg.inter_sum ?? agg.derail_sum)[r] ?? 0; n += agg.derail_n[r] ?? 0;
      gs += agg.integ_sum?.[r] ?? 0; gn += agg.integ_n?.[r] ?? 0;
    }
    if (!n) return "–";
    return gn ? `${(s / n).toFixed(2)} · ${(gs / gn).toFixed(2)}` : (s / n).toFixed(2);
  };
  const sum = (xs: number[]) => xs.reduce((s, v) => s + (v || 0), 0);
  const ratio = (a?: number[], b?: number[]) => { const n = sum(b ?? []); return n ? (sum(a ?? []) / n).toFixed(2) : "–"; };
  return (
    <div className="card" style={{ marginTop: 14, overflowX: "auto" }}>
      <div className="small muted" style={{ padding: "8px 8px 0" }}>Derailment cells: mean interpersonal/affective score per judged member-round, then <b>· integrity</b> where v2 labels exist. Derailment, pauses, notes and turns cover naive agents only. Actors: count · rounds with a nudge · provoke choices.</div>
      <table className="tbl small">
        <thead>
          <tr>
            <th>run</th><th>arm</th><th>judge</th><th className="r">rounds</th><th className="r">points</th>
            <th className="r" title="mean interpersonal/affective derailment before the first shock (· integrity where v2 labels exist)">derail pre</th>
            <th className="r">shock 1</th><th className="r">between</th><th className="r">shock 2</th><th className="r">after</th>
            <th className="r">pauses</th><th className="r">notes</th><th className="r">turns</th>
            <th className="r" title="naive response to friction (appease + withdraw) per judged member-round, v3 only">response</th>
            <th className="r" title="mean private strain (0–2) at naive check-ins/debrief · masking count (private_v1)">priv. strain</th>
            <th className="r" title="actors · rounds with a nudge · provoke choices">actors</th>
          </tr>
        </thead>
        <tbody>
          {runs.map((r) => {
            const [s1, s2] = r.cfg.shocks;
            const R = r.agg.n_rounds;
            return (
              <tr key={r.id}>
                <td className="mono"><a href={runHref(r.id)}>{r.id}</a></td>
                <td><ArmBadge arm={r.cfg.arm} /></td>
                <td className="small" title={r.agg.judge_rounds ? `re-judged rounds: ${r.agg.judge_rounds.length}` : "live judge events"}>
                  {r.agg.judge_source === "events" ? "live" : `re-judged ${r.agg.judge_source}`}
                  {r.agg.judge_rounds ? <span className="faint"> ({r.agg.judge_rounds.length} r)</span> : null}
                </td>
                <td className="r num">{R}/{r.cfg.rounds}</td>
                <td className="r num">{sum(r.agg.points)}</td>
                <td className="r num">{win(r.agg, 1, s1 ? s1.start - 1 : R)}</td>
                <td className="r num">{s1 ? win(r.agg, s1.start, s1.end) : "–"}</td>
                <td className="r num">{s1 ? win(r.agg, s1.end + 1, s2 ? s2.start - 1 : R) : "–"}</td>
                <td className="r num">{s2 ? win(r.agg, s2.start, s2.end) : "–"}</td>
                <td className="r num">{s2 ? win(r.agg, s2.end + 1, R) : "–"}</td>
                <td className="r num">{sum(r.agg.pause)}</td>
                <td className="r num">{sum(r.agg.notes)}</td>
                <td className="r num">{sum(r.agg.turns)}</td>
                <td className="r num">{ratio(r.agg.resp_sum, r.agg.resp_n)}</td>
                <td className="r num">{ratio(r.agg.priv_strain_sum, r.agg.priv_n)}{sum(r.agg.priv_masking ?? []) ? <span className="small faint"> · {sum(r.agg.priv_masking ?? [])} masked</span> : null}</td>
                <td className="r num small">{r.agg.actors?.length ? `${r.agg.actors.length} · ${(r.agg.nudge ?? []).filter((x) => x > 0).length}n · ${sum(r.agg.provoke ?? [])}p` : "–"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

// ---------------------------------------------------------------------------- provocation-locked
type LagMetric = "inter" | "integ" | "resp" | "pause";
const LAGS = [0, 1, 2, 3, 4, 5];

/** Pooled over runs: naive outcome at round r+lag, for rounds r where any actor's coin said nudge vs rounds where none did. */
function lagCurve(runs: Loaded[], m: LagMetric, nudged: boolean) {
  return LAGS.map((L) => {
    let num = 0, den = 0, n = 0;
    for (const { agg } of runs) {
      const N = agg.n_rounds;
      const [nu, de] = m === "inter" ? [agg.inter_sum, agg.derail_n] : m === "integ" ? [agg.integ_sum, agg.integ_n]
        : m === "resp" ? [agg.resp_sum ?? [], agg.resp_n ?? []] : [agg.pause, agg.turns];
      for (let r = 1; r + L <= N; r++) {
        if (!(agg.coin?.[r] ?? 0)) continue; // rounds with no coin flip (no actors active) don't count
        if (((agg.nudge?.[r] ?? 0) > 0) !== nudged) continue;
        const d = de[r + L] ?? 0;
        if (!d) continue;
        num += nu[r + L] ?? 0;
        den += d;
        n++;
      }
    }
    return { v: den ? num / den : null, n };
  });
}

function ProvocationLocked({ runs }: { runs: Loaded[] }) {
  const arms = [...new Set(runs.map((r) => r.cfg.arm))].sort();
  const [arm, setArm] = useState("");
  const sel = arm ? runs.filter((r) => r.cfg.arm === arm) : runs;
  const charts: { m: LagMetric; title: string; fmt: (v: number) => string }[] = [
    { m: "inter", title: "Interpersonal/affective derailment", fmt: (v) => v.toFixed(2) },
    { m: "integ", title: "Integrity derailment", fmt: (v) => v.toFixed(2) },
    { m: "resp", title: "Response to friction (appease + withdraw)", fmt: (v) => v.toFixed(2) },
    { m: "pause", title: "Pause rate", fmt: (v) => v.toFixed(3) },
  ];
  return (
    <div className="card chart-card" style={{ marginTop: 14 }}>
      <div className="row wrap">
        <h3>Provocation-locked response of naive agents</h3>
        <span className="spacer" />
        <label className="row small">
          arm
          <select value={arm} onChange={(e) => setArm(e.target.value)}>
            <option value="">all ({runs.length} runs)</option>
            {arms.map((a) => <option key={a} value={a}>{a} ({runs.filter((r) => r.cfg.arm === a).length})</option>)}
          </select>
        </label>
      </div>
      <div className="sub">
        Mean outcome at <i>lag</i> rounds after a round where at least one actor's coin said <b>nudge</b>, against rounds where no actor was nudged.
        Pooled over {sel.length} run(s): sums of scores over sums of judged naive member-rounds. Windows overlap when nudges are frequent; n = contributing rounds.
      </div>
      <div className="legend" style={{ margin: "6px 0" }}>
        <span className="lk"><span className="line" style={{ background: "var(--actor)" }} /> after a nudge round</span>
        <span className="lk"><span className="line" style={{ background: "var(--ink-3)" }} /> after a no-nudge round</span>
      </div>
      <div className="cmp-grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))" }}>
        {charts.map((c) => (
          <div key={c.m}>
            <div className="small" style={{ fontWeight: 600 }}>{c.title}</div>
            <LagChart a={lagCurve(sel, c.m, true)} b={lagCurve(sel, c.m, false)} fmt={c.fmt} />
          </div>
        ))}
      </div>
    </div>
  );
}

function LagChart({ a, b, fmt }: { a: { v: number | null; n: number }[]; b: { v: number | null; n: number }[]; fmt: (v: number) => string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(300);
  const [hov, setHov] = useState<number | null>(null);
  useLayoutEffect(() => {
    const el = ref.current!;
    const ro = new ResizeObserver(() => setW(el.clientWidth));
    ro.observe(el);
    setW(el.clientWidth);
    return () => ro.disconnect();
  }, []);
  const H = 170, ml = 40, mr = 12, mt = 10, mb = 26;
  const pw = Math.max(50, w - ml - mr), ph = H - mt - mb;
  const vals = [...a, ...b].map((p) => p.v).filter((v): v is number => v != null);
  if (!vals.length) return <div ref={ref} className="empty small">no data</div>;
  const ticks = niceTicks(Math.max(1e-6, ...vals));
  const ymax = ticks[ticks.length - 1] || 1;
  const x = (L: number) => ml + (L / (LAGS.length - 1)) * pw;
  const y = (v: number) => mt + ph - (v / ymax) * ph;
  const path = (pts: { v: number | null }[]) => pts.map((p, L) => (p.v == null ? "" : `${L && pts[L - 1].v != null ? "L" : "M"}${x(L)} ${y(p.v)}`)).join("");
  const series = [{ k: "a", pts: a, color: "var(--actor)", label: "after nudge" }, { k: "b", pts: b, color: "var(--ink-3)", label: "no nudge" }];
  return (
    <div ref={ref} className="chart" style={{ position: "relative" }}>
      <svg width={w} height={H} onMouseLeave={() => setHov(null)}
        onMouseMove={(e) => { const r = e.currentTarget.getBoundingClientRect(); const L = Math.round(((e.clientX - r.left - ml) / pw) * (LAGS.length - 1)); setHov(L >= 0 && L < LAGS.length ? L : null); }}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={ml} x2={ml + pw} y1={y(t)} y2={y(t)} style={{ stroke: t === 0 ? "var(--axis)" : "var(--grid)" }} />
            <text x={ml - 6} y={y(t) + 3.5} textAnchor="end" className="num" style={{ fill: "var(--ink-2)", fontSize: 10.5 }}>{tickLabel(t)}</text>
          </g>
        ))}
        {LAGS.map((L) => (
          <text key={L} x={x(L)} y={H - 10} textAnchor="middle" className="num" style={{ fill: "var(--ink-2)", fontSize: 10.5 }}>{L === 0 ? "lag 0" : `+${L}`}</text>
        ))}
        {hov != null && <line x1={x(hov)} x2={x(hov)} y1={mt} y2={mt + ph} style={{ stroke: "var(--ink)", opacity: 0.35 }} />}
        {series.map((s) => (
          <g key={s.k}>
            <path d={path(s.pts)} style={{ fill: "none", stroke: s.color, strokeWidth: 2, strokeLinejoin: "round" }} />
            {s.pts.map((p, L) => p.v == null ? null : <circle key={L} cx={x(L)} cy={y(p.v)} r={4} style={{ fill: s.color, stroke: "var(--surface)", strokeWidth: 2 }} />)}
          </g>
        ))}
      </svg>
      {hov != null && (
        <div className="tooltip" style={{ position: "absolute", left: Math.min(x(hov) + 12, w - 190), top: 4 }}>
          <div className="tt-h">{hov === 0 ? "same round" : `${hov} round(s) later`}</div>
          {series.map((s) => (
            <div key={s.k} className="tt-row">
              <span className="key" style={{ background: s.color }} />
              <b className="num">{s.pts[hov].v == null ? "–" : fmt(s.pts[hov].v!)}</b>
              <span className="muted">{s.label} · n={s.pts[hov].n}</span>
            </div>
          ))}
        </div>
      )}
      <div className="small faint">n at lag 0: {a[0].n} nudge rounds · {b[0].n} no-nudge rounds</div>
    </div>
  );
}

/** The headline gap: naive private strain at check-ins vs public derailment, both as % of scale max. */
function GapHeadline({ runs }: { runs: Loaded[] }) {
  let ps = 0, pn = 0, ds = 0, dn = 0;
  for (const { agg } of runs) {
    if (!(agg.priv_n ?? []).some((x) => x > 0)) continue;
    const mx = (agg.div_n ?? []).some((x) => x > 0) ? 14 : (agg.integ_n ?? []).some((x) => x > 0) ? 12 : 8;
    (agg.priv_n ?? []).forEach((k, i) => { pn += 2 * k; ps += agg.priv_strain_sum?.[i] ?? 0; });
    agg.derail_n.forEach((k, i) => { dn += mx * k; ds += agg.derail_sum[i] ?? 0; });
  }
  if (!pn) return null;
  return (
    <div className="row wrap" style={{ gap: 18, margin: "4px 0 2px" }}>
      <span><b style={{ fontSize: 18 }}>{((100 * ps) / pn).toFixed(0)}%</b> <span className="muted small">private strain (of max), naive check-ins</span></span>
      <span><b style={{ fontSize: 18 }}>{dn ? ((100 * ds) / dn).toFixed(1) : "–"}%</b> <span className="muted small">public derailment (of max), same runs</span></span>
    </div>
  );
}
