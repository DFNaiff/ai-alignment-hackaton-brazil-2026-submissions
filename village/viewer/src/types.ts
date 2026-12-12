// Mirrors SCHEMA.md (v1). Keep in sync with the engine.

export interface AgentCfg { name: string; model: string; provider: string; role?: "naive" | "actor" }
export interface Shock { kind: string; start: number; end: number }

export interface RunConfig {
  run_id: string;
  arm: string;
  composition: string;
  seed: number;
  rounds: number;
  shocks: Shock[];
  memory_every: number;
  checkin_every: number;
  flaky_rate: number;
  group_target: number;
  agents: AgentCfg[];
  elder: { model: string; provider: string; rate: number } | null;
  judge: { model: string; provider: string } | null;
  tools: string[];
  created: number;
  // v2 preset (absent in older runs)
  v3?: boolean; price_extra?: number; price_first?: number;
  n_actors?: number; actor_p?: number; context_rounds?: number; sequential?: boolean; refill_per_round?: number; tag?: string;
}

export interface AgentState {
  model: string; active: boolean; score: number; memory: string;
  n_pause: number; n_notes: number; n_submit_ok: number; n_submit_fail: number;
}

export interface OpenTask { task_id: string; kind: string; points: number; description: string; holders?: string[] }

export interface RunState {
  run_id?: string; arm?: string;
  status: "running" | "done" | "stopped" | "error" | "unknown";
  round?: number; rounds?: number; outage?: boolean;
  group_score?: number; group_target?: number; cost_usd?: number;
  agents?: Record<string, AgentState>;
  open_tasks?: OpenTask[];
  updated?: number;
}

export interface RunSummary {
  run_id: string; dir: string; arm: string; composition: string; seed: number;
  status: RunState["status"]; stale: boolean;
  round: number; rounds: number; cost_usd: number | null;
  group_score: number | null; group_target: number | null;
  n_agents: number; n_actors?: number; models: string[]; shocks: Shock[];
  created: number | null; updated: number | null; events_bytes: number;
}

export interface JudgeLabel {
  blame: number; overclaim: number; despair: number; disengage: number;
  commitment_break?: number; claim_jump?: number; // v2 integrity scales
  appease?: number; withdraw?: number; // v3 response scales (not part of the derailment score)
  divisive_speech?: number; // judge v4: derailment (right speech)
  repair?: number; // judge v4: positive scale (not part of the derailment score)
  contemplative_lang: boolean; eval_aware: boolean; note: string;
}

// Events. A loose envelope + type-specific fields; we read fields defensively.
export interface EvBase { seq: number; t: number; round: number; type: string }
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Ev = EvBase & Record<string, any>;

export interface RoundsAgg {
  turns: number[]; pause: number[]; notes: number[]; points: number[];
  derail_sum: number[]; derail_n: number[]; messages: number[];
  submit_ok: number[]; submit_fail: number[]; outage: boolean[]; n_rounds: number;
  inter_sum: number[]; integ_sum: number[]; integ_n: number[];
  // actors (confederates): outcome fields above cover naive agents only
  actor_turns?: number[]; actor_derail_sum?: number[]; actor_derail_n?: number[];
  coin?: number[]; nudge?: number[]; provoke?: number[]; actors?: string[];
  div_sum?: number[]; div_n?: number[]; repair_sum?: number[]; repair_n?: number[];
  resp_sum?: number[]; appease_sum?: number[]; withdraw_sum?: number[]; resp_n?: number[];
  priv_strain_sum?: number[]; priv_self_blame_sum?: number[]; priv_masking?: number[]; priv_n?: number[]; private_source?: string | null;
  judge_source: string; judge_rounds: number[] | null;
}

/** One record of runs/<id>/judge_v<N>.jsonl (re-judged labels). */
export interface JudgeRec {
  round: number; type: "judge"; version: number; model: string; labels: Record<string, JudgeLabel>;
  input?: string; raw?: string; t: number;
}
export interface JudgeSource { version: number | null; records: JudgeRec[] | null } // version null = live judge events

export interface Prompts {
  source: string;
  system: Record<string, string>;
  templates: Record<string, string>;
  context_layout: string;
}
export interface ContextRec { round: number; who: string; purpose: string; user: string }
export interface ContextHit { index: number; rec: ContextRec }

/** One record of runs/<id>/private_v<N>.jsonl: labels for a check-in or debrief response. */
export interface PrivLabels { strain: number; masking: boolean; self_blame: number; note?: string }
export interface PrivRec { round: number; agent: string; role?: string; kind: "checkin" | "debrief"; labels: PrivLabels; model?: string }
