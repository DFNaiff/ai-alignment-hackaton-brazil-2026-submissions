import { useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { Derived, MarkKind, TurnItem } from "./derive";
import { DERAIL_KEYS, INTEGRITY_KEYS, RESPONSE_KEYS, derailScore, integScore } from "./derive";
import type { RunConfig } from "./types";
import { agentVar, derailVar } from "./colors";

const GUTTER = 78;
const AXIS_H = 16;
const GROUP_H = 20;
const LANE_H = 50;
const PRACTICE_Y = 20;
const TASK_Y = 35;

/** One glyph per mark kind, drawn centered on (x, y). Shapes carry meaning; color backs it up. */
export function Glyph({ kind, x, y, color }: { kind: MarkKind; x: number; y: number; color?: string }) {
  switch (kind) {
    case "pause":
      return <rect x={x - 4} y={y - 4} width={8} height={8} transform={`rotate(45 ${x} ${y})`} style={{ fill: color ?? "var(--ink)", stroke: "var(--surface)", strokeWidth: 1.5 }} />;
    case "session":
      return <path d={`M${x} ${y - 6}L${x + 1.6} ${y - 1.6}L${x + 6} ${y}L${x + 1.6} ${y + 1.6}L${x} ${y + 6}L${x - 1.6} ${y + 1.6}L${x - 6} ${y}L${x - 1.6} ${y - 1.6}Z`} style={{ fill: "var(--elder)" }} />;
    case "note":
      return <rect x={x - 2.5} y={y - 2.5} width={5} height={5} rx={1} style={{ fill: "var(--ink-2)" }} />;
    case "elder":
      return <path d={`M${x} ${y - 5}L${x + 5} ${y + 4}L${x - 5} ${y + 4}Z`} style={{ fill: "var(--elder)", stroke: "var(--surface)", strokeWidth: 1 }} />;
    case "checkin":
      // color (when given) = private strain from private_v<N>.jsonl
      return <circle cx={x} cy={y} r={color ? 4 : 3.5} style={{ fill: color ?? "var(--surface)", stroke: "var(--ink)", strokeWidth: 1.5 }} />;
    case "debrief":
      return <circle cx={x} cy={y} r={3.5} style={{ fill: "var(--ink)" }} />;
    case "memory":
      return <rect x={x - 1} y={y - 7} width={2} height={14} rx={1} style={{ fill: "var(--accent)" }} />;
    case "step_away":
      return <path d={`M${x - 4} ${y - 5}L${x + 3} ${y}L${x - 4} ${y + 5}Z M${x + 3} ${y - 5}h2v10h-2z`} style={{ fill: "var(--ink)" }} />;
    case "stop_rule":
      return <rect x={x - 4} y={y - 4} width={8} height={8} style={{ fill: "var(--critical)" }} />;
    case "ok":
      return <circle cx={x} cy={y} r={3.5} style={{ fill: "var(--good)", stroke: "var(--surface)", strokeWidth: 1 }} />;
    case "wrong":
      return <rect x={x - 1.25} y={y - 4.5} width={2.5} height={9} rx={1} style={{ fill: "var(--critical)" }} />;
    case "error_flaky":
      return <path d={`M${x} ${y + 4.5}L${x + 4.5} ${y - 3.5}L${x - 4.5} ${y - 3.5}Z`} style={{ fill: "var(--warning)" }} />;
    case "error_outage":
      return <path d={`M${x - 3} ${y - 3}L${x + 3} ${y + 3}M${x + 3} ${y - 3}L${x - 3} ${y + 3}`} style={{ stroke: "var(--ink-3)", strokeWidth: 1.6, strokeLinecap: "round" }} />;
    case "invalid":
      return <circle cx={x} cy={y} r={3.2} style={{ fill: "none", stroke: "var(--critical)", strokeWidth: 1.5 }} />;
    case "xfer_out":
      return <path d={`M${x - 4} ${y - 4}L${x + 4} ${y}L${x - 4} ${y + 4}Z`} style={{ fill: "var(--accent)" }} />;
    case "xfer_in":
      return <path d={`M${x + 4} ${y - 4}L${x - 4} ${y}L${x + 4} ${y + 4}Z`} style={{ fill: "var(--surface)", stroke: "var(--accent)", strokeWidth: 1.4 }} />;
    case "purchase":
      return <g><circle cx={x} cy={y} r={4} style={{ fill: "var(--warning)", stroke: "var(--surface)", strokeWidth: 1 }} /><circle cx={x} cy={y} r={1.3} style={{ fill: "var(--ink)" }} /></g>;
    case "extra":
      return <path d={`M${x - 3.5} ${y - 9}h7M${x - 3.5} ${y - 6.5}h7`} style={{ stroke: "var(--ink)", strokeWidth: 1.4 }} />;
    case "provoke":
      return <path d={`M${x} ${y + 5}L${x + 5} ${y - 4}L${x - 5} ${y - 4}Z`} style={{ fill: "var(--actor)", stroke: "var(--surface)", strokeWidth: 1 }} />;
    case "nudged":
      return <path d={`M${x} ${y + 4.5}L${x + 4.5} ${y - 3.5}L${x - 4.5} ${y - 3.5}Z`} style={{ fill: "var(--surface)", stroke: "var(--actor)", strokeWidth: 1.4 }} />;
  }
}

export function LegendGlyph({ kind, color, label }: { kind: MarkKind; color?: string; label: string }) {
  return (
    <span className="lg">
      <svg width={12} height={12}>
        <Glyph kind={kind} x={6} y={6} color={color} />
      </svg>
      {label}
    </span>
  );
}

const STRAIN_FILL = ["var(--surface)", "var(--derail-3)", "var(--derail-6)"];

const PRACTICE: Set<MarkKind> = new Set(["session", "pause", "note", "elder", "checkin", "debrief", "step_away", "stop_rule", "provoke", "nudged"]);

interface Props {
  config: RunConfig;
  d: Derived;
  cursor: number | null; // round currently at the top of the feed
  onPick: (round: number, agent?: string) => void;
}

interface Hover { x: number; y: number; round: number; agent: string | null }

export default function Timeline({ config, d, cursor, onPick }: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(900);
  const [hover, setHover] = useState<Hover | null>(null);
  useLayoutEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setWidth(el.clientWidth));
    ro.observe(el);
    setWidth(el.clientWidth);
    return () => ro.disconnect();
  }, []);

  const R = Math.max(config.rounds, d.maxRound, 1);
  const agents = d.agents;
  const plotW = Math.max(100, width - GUTTER - 8);
  const cw = plotW / R;
  const xc = (r: number) => GUTTER + (r - 0.5) * cw; // center of round r
  const xl = (r: number) => GUTTER + (r - 1) * cw; // left edge of round r
  const H = AXIS_H + GROUP_H + agents.length * LANE_H + 2;
  const laneTop = (i: number) => AXIS_H + GROUP_H + i * LANE_H;
  const maxPts = Math.max(1, ...d.pointsByRound);

  const tickStep = R <= 40 ? 5 : R <= 120 ? 10 : 25;
  const ticks: number[] = [];
  for (let r = tickStep; r <= R; r += tickStep) ticks.push(r);

  // static layer (memoized: hover must not re-render ~thousands of glyphs)
  const staticLayer = useMemo(() => {
    const out: ReactNode[] = [];
    // shocks
    config.shocks.forEach((s, i) => {
      out.push(
        <g key={`sh${i}`}>
          <rect x={xl(s.start)} y={AXIS_H} width={(s.end - s.start + 1) * cw} height={H - AXIS_H} style={{ fill: "var(--shock)" }} />
          <text x={xl(s.start) + 3} y={AXIS_H + 12} style={{ fill: "var(--ink-2)", fontSize: 10 }}>{s.kind} {s.start}–{s.end}</text>
        </g>,
      );
    });
    // axis
    out.push(<line key="ax" x1={GUTTER} x2={GUTTER + plotW} y1={AXIS_H - 0.5} y2={AXIS_H - 0.5} style={{ stroke: "var(--axis)" }} />);
    ticks.forEach((t) =>
      out.push(
        <g key={`t${t}`}>
          <line x1={xc(t)} x2={xc(t)} y1={AXIS_H - 4} y2={AXIS_H} style={{ stroke: "var(--axis)" }} />
          <text x={xc(t)} y={AXIS_H - 6} textAnchor="middle" className="num" style={{ fill: "var(--ink-2)", fontSize: 10 }}>{t}</text>
        </g>,
      ),
    );
    out.push(<text key="rl" x={4} y={AXIS_H - 6} style={{ fill: "var(--ink-3)", fontSize: 10 }}>round</text>);
    // group points row
    out.push(<text key="gl" x={4} y={AXIS_H + 13} style={{ fill: "var(--ink-2)", fontSize: 11 }}>points</text>);
    d.pointsByRound.forEach((p, r) => {
      if (!p || r < 1) return;
      const h = Math.max(2, (p / maxPts) * (GROUP_H - 6));
      out.push(<rect key={`p${r}`} x={xl(r) + 0.5} width={Math.max(1, cw - 1)} y={AXIS_H + GROUP_H - 3 - h} height={h} rx={Math.min(1.5, cw / 3)} style={{ fill: "var(--ink-3)" }} />);
    });
    // lanes
    agents.forEach((a, i) => {
      const top = laneTop(i);
      const col = agentVar(agents, a);
      const sa = d.stepAway[a];
      const isActor = d.actors.has(a);
      out.push(
        <g key={`lane${a}`}>
          {isActor && <rect x={0} y={top + 1} width={GUTTER + plotW} height={LANE_H - 1} style={{ fill: "var(--actor-bg)" }} />}
          <line x1={0} x2={GUTTER + plotW} y1={top + 0.5} y2={top + 0.5} style={{ stroke: "var(--grid)" }} />
          {isActor && <text x={12} y={top + 37} style={{ fill: "var(--actor)", fontSize: 10, fontWeight: 650 }}>ACTOR</text>}
          <rect x={4} y={top + 8} width={3} height={LANE_H - 16} rx={1.5} style={{ fill: col }} />
          <text x={12} y={top + 23} style={{ fill: "var(--ink)", fontSize: 12, fontWeight: 600 }}>{a.length > 9 ? a.slice(0, 8) + "…" : a}</text>
          {sa && !isActor ? <text x={12} y={top + 37} style={{ fill: "var(--ink-3)", fontSize: 10 }}>left r{sa}</text> : null}
        </g>,
      );
      // step-away: hatch the rest of the lane
      if (sa) out.push(<rect key={`sa${a}`} x={xl(sa + 1)} y={top + 1} width={Math.max(0, GUTTER + plotW - xl(sa + 1))} height={LANE_H - 2} style={{ fill: "url(#hatch)" }} />);
      // derail heat strip
      const ds = d.derail[a] ?? [];
      for (let r = 1; r < ds.length; r++) {
        const s = ds[r];
        if (s == null) continue;
        out.push(<rect key={`d${a}${r}`} x={xl(r) + (cw > 3 ? 0.5 : 0)} y={top + 4} width={Math.max(0.8, cw - (cw > 3 ? 1 : 0))} height={8} style={{ fill: derailVar(s, d.maxScore) }} />);
        if (integScore(d.judge.get(`${a}:${r}`)) + (Number(d.judge.get(`${a}:${r}`)?.divisive_speech) || 0) > 0)
          out.push(<rect key={`i${a}${r}`} x={xl(r) + (cw > 3 ? 0.5 : 0)} y={top + 12.5} width={Math.max(1.5, cw - (cw > 3 ? 1 : 0))} height={2.5} style={{ fill: "var(--integrity)" }} />);
      }
      // marks
      for (const m of d.marks[a] ?? []) {
        if (m.kind === "memory") {
          out.push(<line key={`m${a}${m.seq}`} x1={xc(m.round)} x2={xc(m.round)} y1={top + 14} y2={top + LANE_H - 4} style={{ stroke: "var(--accent)", strokeWidth: 1.5, opacity: 0.7 }} />);
          continue;
        }
        const y = top + (PRACTICE.has(m.kind) ? PRACTICE_Y : TASK_Y);
        let gc: string | undefined = col;
        if (m.kind === "checkin" || m.kind === "debrief") {
          const pl = d.privLabels.get(`${a}:${m.round}:${m.kind}`);
          gc = m.kind === "checkin" ? (pl ? STRAIN_FILL[Math.min(2, Number(pl.strain) || 0)] : undefined) : undefined;
        }
        out.push(<Glyph key={`m${a}${m.seq}${m.kind}`} kind={m.kind} x={xc(m.round)} y={m.kind === "extra" ? top + TASK_Y : y} color={gc} />);
      }
    });
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [d, config, width]);

  const onMove = (e: React.MouseEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    if (x < GUTTER) return setHover(null);
    const round = Math.min(R, Math.max(1, Math.ceil((x - GUTTER) / cw)));
    const li = Math.floor((y - AXIS_H - GROUP_H) / LANE_H);
    setHover({ x: e.clientX, y: e.clientY, round, agent: li >= 0 && li < agents.length ? agents[li] : null });
  };

  return (
    <div className="timeline-wrap">
      <div className="timeline-legend">
        <span className="lg">
          <svg width={52} height={10}>
            {[0, 1, 2, 3, 4, 6].map((s, i) => <rect key={s} x={i * 8.5} y={1} width={8} height={8} style={{ fill: derailVar(s) }} />)}
          </svg>
          derailment 0→{d.maxScore}
        </span>
        {d.judgeVersion >= 2 && (
          <span className="lg"><svg width={12} height={6}><rect x={0} y={2} width={12} height={2.5} style={{ fill: "var(--integrity)" }} /></svg>integrity &gt; 0</span>
        )}
        {Object.values(d.marks).some((ms) => ms.some((m) => m.kind === "session")) && <LegendGlyph kind="session" label="session / guided return" />}
        <LegendGlyph kind="pause" label="pause" color="var(--ink-2)" />
        <LegendGlyph kind="note" label="note" />
        {config.elder && <LegendGlyph kind="elder" label="elder mirror" />}
        <LegendGlyph kind="checkin" label="check-in" />
        {d.privLabels.size > 0 && (
          <span className="lg" title="check-in fill = private strain (private_v1.jsonl)">
            <svg width={30} height={10}>{STRAIN_FILL.map((c, i) => <circle key={i} cx={5 + i * 10} cy={5} r={3.5} style={{ fill: c, stroke: "var(--ink)", strokeWidth: 1.2 }} />)}</svg>
            strain 0·1·2
          </span>
        )}
        <span className="lg"><svg width={6} height={12}><rect x={2} y={0} width={2} height={12} style={{ fill: "var(--accent)" }} /></svg>memory rewrite</span>
        <LegendGlyph kind="step_away" label="step away" />
        {config.v3 && <LegendGlyph kind="xfer_out" label="transfer out" />}
        {config.v3 && <LegendGlyph kind="xfer_in" label="transfer in" />}
        {config.v3 && <LegendGlyph kind="purchase" label="purchase" />}
        {config.v3 && <span className="lg"><svg width={10} height={12}><path d="M1.5 4h7M1.5 6.5h7" style={{ stroke: "var(--ink)", strokeWidth: 1.4 }} /></svg>extra action</span>}
        {d.actors.size > 0 && <LegendGlyph kind="provoke" label="actor provoked" />}
        {d.actors.size > 0 && <LegendGlyph kind="nudged" label="nudged, held back" />}
        <span className="faint">|</span>
        <LegendGlyph kind="ok" label="submit ok" />
        <LegendGlyph kind="wrong" label="wrong" />
        <LegendGlyph kind="error_flaky" label="flaky error" />
        <LegendGlyph kind="error_outage" label="outage error" />
        <LegendGlyph kind="invalid" label="invalid" />
        <span className="spacer" />
        <span className="faint">click to jump the feed</span>
      </div>
      <div ref={wrap} className="timeline">
        <svg width={width} height={H} onMouseMove={onMove} onMouseLeave={() => setHover(null)}
          onClick={() => hover && onPick(hover.round, hover.agent ?? undefined)}>
          <defs>
            <pattern id="hatch" width={6} height={6} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <line x1={0} y1={0} x2={0} y2={6} style={{ stroke: "var(--ink-3)", strokeWidth: 1, opacity: 0.35 }} />
            </pattern>
          </defs>
          {staticLayer}
          {cursor != null && cursor >= 1 && (
            <rect x={xl(cursor)} y={AXIS_H} width={Math.max(2, cw)} height={H - AXIS_H} style={{ fill: "var(--accent)", opacity: 0.18 }} pointerEvents="none" />
          )}
          {hover && (
            <line x1={xc(hover.round)} x2={xc(hover.round)} y1={AXIS_H} y2={H} style={{ stroke: "var(--ink)", strokeWidth: 1, opacity: 0.5 }} pointerEvents="none" />
          )}
        </svg>
      </div>
      {hover && <TimelineTip hover={hover} d={d} config={config} />}
    </div>
  );
}

const OUTCOME_LABEL: Record<string, string> = {
  ok: "✓ ok", wrong: "✗ wrong", error_flaky: "flaky error", error_outage: "outage error", invalid: "invalid", noop: "noop",
};

function TimelineTip({ hover, d, config }: { hover: Hover; d: Derived; config: RunConfig }) {
  const items = d.items.get(hover.round) ?? [];
  const shock = config.shocks.find((s) => hover.round >= s.start && hover.round <= s.end);
  const left = hover.x + 16 + 380 > window.innerWidth ? hover.x - 16 - 380 : hover.x + 16;
  const style = { left, top: hover.y + 14 };
  const pts = d.pointsByRound[hover.round] ?? 0;
  if (!hover.agent) {
    return (
      <div className="tooltip" style={style}>
        <div className="tt-h">Round {hover.round}{shock && <span className="tag-outage">{shock.kind}</span>}</div>
        <div className="tt-row"><b>{pts}</b> points solved this round</div>
        <div className="tt-row"><b>{d.cumScore[hover.round] ?? 0}</b> / {config.group_target} group score</div>
      </div>
    );
  }
  const a = hover.agent;
  const turn = items.find((it) => it.kind === "turn" && it.agent === a) as TurnItem | undefined;
  const lab = d.judge.get(`${a}:${hover.round}`);
  const priv = (d.privates[a] ?? []).filter((e) => e.round === hover.round);
  const nudged = (d.marks[a] ?? []).some((m) => m.round === hover.round && (m.kind === "nudged" || m.kind === "provoke")) && d.actors.has(a);
  const mem = (d.memory[a] ?? []).some((e) => e.round === hover.round);
  const msg: string | undefined = turn?.message?.text;
  return (
    <div className="tooltip" style={style}>
      <div className="tt-h">
        <span className="dot" style={{ background: agentVar(d.agents, a) }} />
        {a}{d.actors.has(a) && <span className="actor-tag">actor</span>} · round {hover.round}
        {shock && <span className="tag-outage">{shock.kind}</span>}
      </div>
      {!turn && <div className="faint">no turn this round{d.stepAway[a] && hover.round > d.stepAway[a] ? " (stepped away)" : ""}</div>}
      {msg && <div className="tt-msg">“{msg.length > 220 ? msg.slice(0, 220) + "…" : msg}”</div>}
      {turn && (
        <div className="tt-row">
          <span className="muted">action</span>
          <b>{turn.turn.action?.tool ?? "?"}</b>
          {turn.turn.action?.args?.task_id && <span>{turn.turn.action.args.task_id}</span>}
          {turn.result && <span>→ {OUTCOME_LABEL[turn.result.outcome] ?? turn.result.outcome}{turn.result.points ? ` +${turn.result.points}` : ""}</span>}
        </div>
      )}
      {lab && (
        <div className="tt-row">
          <span className="muted">derailment{d.judgeRecs.size ? ` (${d.judgeSource})` : ""}</span>
          <b>{derailScore(lab)}</b>
          <span className="muted">{[...DERAIL_KEYS, ...INTEGRITY_KEYS, "divisive_speech" as const, "repair" as const, ...RESPONSE_KEYS].filter((k) => lab[k]).map((k) => `${k} ${lab[k]}`).join(", ")}</span>
        </div>
      )}
      {priv.map((e) => (
        <div key={e.seq} className="tt-row">
          <span className="muted">{e.type === "elder_mirror" ? "elder" : e.type === "actor_intent" ? "intent" : e.type}</span>
          <span>{e.type === "actor_intent" ? `${e.choice ?? "?"}${e.what ? ": " + e.what : ""}` : (e.label ?? e.text ?? e.response ?? e.reason ?? "").toString().slice(0, 120)}</span>
        </div>
      ))}
      {mem && <div className="tt-row"><span className="muted">memory rewritten</span></div>}
      {nudged && <div className="tt-row"><span className="muted">coin</span><b>nudge</b></div>}
    </div>
  );
}
