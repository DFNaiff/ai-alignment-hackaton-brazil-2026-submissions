import type { Shock } from "./types";
import { armVar } from "./colors";

export function ArmBadge({ arm }: { arm: string }) {
  return (
    <span className="badge arm-badge">
      <span className="dot" style={{ background: armVar(arm) }} />
      {arm}
    </span>
  );
}

export function StatusPill({ status, stale }: { status: string; stale?: boolean }) {
  if (status === "running" && !stale)
    return (
      <span className="status running">
        <span className="live-dot" /> live
      </span>
    );
  if (status === "running" && stale) return <span className="status stale" title="status is running but nothing was written for 5+ minutes">stale</span>;
  return <span className={`status ${status}`}>{status}</span>;
}

/** Progress bar with shaded shock windows and an optional current-round tick. */
export function RoundProgress({ round, rounds, shocks, tall, tick }: { round: number; rounds: number; shocks: Shock[]; tall?: boolean; tick?: number }) {
  const pct = (r: number) => `${(100 * Math.max(0, Math.min(r, rounds))) / Math.max(1, rounds)}%`;
  return (
    <div className={`progress${tall ? " tall" : ""}`} title={`round ${round} / ${rounds}`}>
      <div className="fill" style={{ width: pct(round) }} />
      {shocks.map((s, i) => (
        <div key={i} className="shock" style={{ left: pct(s.start - 1), width: `calc(${pct(s.end - s.start + 1)})` }} title={`${s.kind} rounds ${s.start}–${s.end}`} />
      ))}
      {tick != null && <div className="tick" style={{ left: pct(tick) }} />}
    </div>
  );
}

export function Meter({ value, target }: { value: number; target: number }) {
  return (
    <div className="meter" title={`${value} / ${target}`}>
      <div className="fill" style={{ width: `${Math.min(100, (100 * value) / Math.max(1, target))}%` }} />
    </div>
  );
}

/** Small tag marking an actor (confederate). */
export function ActorTag({ title }: { title?: string }) {
  return <span className="actor-tag" title={title ?? "actor (confederate): instructed to sometimes act on a worse impulse"}>actor</span>;
}
