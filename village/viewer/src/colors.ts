// Agent identity colors: fixed categorical slots in config order (validated palette, see styles.css).
export const agentVar = (agents: string[], name: string) => {
  const i = agents.indexOf(name);
  return `var(--agent-${i < 0 ? 7 : i % 8})`;
};
const ARMS = ["C0", "C1", "C2", "C3", "C2b", "C12"];
export const armVar = (arm: string) => {
  const i = ARMS.indexOf(arm);
  return i < 0 ? "var(--ink-3)" : `var(--arm-${i})`;
};
export const ARM_ORDER = ARMS;

/** Derailment score 0..max (8 for v1 labels, 12 for v2) -> 8-step sequential ramp variable. */
export const derailVar = (s: number, max = 8) =>
  s <= 0 ? "var(--derail-0)" : `var(--derail-${Math.max(1, Math.min(8, Math.round((s / max) * 8)))})`;
