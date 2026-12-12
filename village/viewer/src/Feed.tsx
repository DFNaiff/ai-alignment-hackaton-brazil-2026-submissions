import { useContext, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { Derived, FeedItem, LooseItem, TurnItem } from "./derive";
import { DERAIL_KEYS, INTEGRITY_KEYS, POSITIVE_KEYS, RESPONSE_KEYS, SPEECH_KEYS, derailScore } from "./derive";
import type { Ev, JudgeLabel, JudgeRec, RunConfig } from "./types";
import { agentVar, derailVar } from "./colors";
import { DiffView } from "./diff";
import { InputToggle, PrivChips, RunCtx } from "./Inputs";
import { ActorTag } from "./common";

export interface Focus { round: number; agent?: string; seq?: number; nonce: number }

const PRIV_KEYS = ["session", "dm", "pause", "note", "elder", "checkin", "memory", "debrief", "actor"] as const;
const PRIV_LABEL: Record<string, string> = { dm: "direct messages", session: "sessions" };
type PrivKey = (typeof PRIV_KEYS)[number];
const privKey = (type: string): PrivKey | null =>
  type === "session_step" || type === "session_end" || type === "guided_return" ? "session"
    : type === "pause" ? "pause" : type === "note" ? "note" : type === "elder_mirror" ? "elder" : type === "checkin" ? "checkin"
    : type === "memory_rewrite" ? "memory" : type === "debrief" ? "debrief"
    : type === "actor_coin" || type === "actor_intent" ? "actor" : type === "dm" ? "dm" : null;
/** actor_coin is only worth showing when it said "nudge". */
const quiet = (e: Ev) => e.type === "actor_coin" && !e.nudge;

interface Filters {
  hidden: string[]; // agents hidden
  showPrivate: boolean;
  priv: Record<PrivKey, boolean>;
  actions: boolean;
  system: boolean;
  onlyDerailed: boolean;
  search: string;
}
const DEFAULT_FILTERS: Filters = {
  hidden: [], showPrivate: true, actions: true, system: true, onlyDerailed: false, search: "",
  priv: { session: true, dm: true, pause: true, note: true, elder: true, checkin: true, memory: true, debrief: true, actor: true },
};
function loadFilters(): Filters {
  try {
    const f = JSON.parse(localStorage.getItem("cv-feed-filters") || "{}");
    return { ...DEFAULT_FILTERS, ...f, hidden: [], search: "", priv: { ...DEFAULT_FILTERS.priv, ...(f.priv ?? {}) } };
  } catch {
    return DEFAULT_FILTERS;
  }
}

interface Props {
  config: RunConfig;
  d: Derived;
  live: boolean;
  version: number;
  focus: Focus | null;
  onCursor: (round: number) => void;
  onPickAgent: (agent: string) => void;
}

const textOf = (e: Ev): string => String(e.text ?? e.response ?? (e.noticed != null ? [e.inner, e.busy, e.noticed, e.set_right, e.witness].filter(Boolean).join(" ") : null) ?? e.label ?? e.reason ?? e.description ?? e.after ?? "");

export default function Feed({ config, d, live, version, focus, onCursor, onPickAgent }: Props) {
  const [f, setF] = useState<Filters>(loadFilters);
  const [expanded, setExpanded] = useState<Set<number>>(new Set());
  const [follow, setFollow] = useState(false);
  const scroller = useRef<HTMLDivElement>(null);
  const followRef = useRef(follow);
  followRef.current = follow;

  useEffect(() => {
    const { hidden: _h, search: _s, ...persist } = f;
    localStorage.setItem("cv-feed-filters", JSON.stringify(persist));
  }, [f]);
  const set = (patch: Partial<Filters>) => setF((x) => ({ ...x, ...patch }));
  const toggleExpand = (seq: number) =>
    setExpanded((s) => {
      const n = new Set(s);
      if (n.has(seq)) n.delete(seq);
      else n.add(seq);
      return n;
    });

  // ------------------------------------------------------------------ filtering
  const rounds = useMemo(() => {
    const q = f.search.trim().toLowerCase();
    const hidden = new Set(f.hidden);
    const privOk = (e: Ev) => {
      if (!f.showPrivate || quiet(e)) return false;
      const k = privKey(e.type);
      return k ? f.priv[k] : true;
    };
    const match = (s: string) => !q || s.toLowerCase().includes(q);
    const out: { r: number; items: FeedItem[] }[] = [];
    const keys = [...d.items.keys()].sort((a, b) => a - b);
    for (const r of keys) {
      const its: FeedItem[] = [];
      for (const it of d.items.get(r)!) {
        if (it.kind === "turn") {
          if (hidden.has(it.agent)) continue;
          if (f.onlyDerailed && derailScore(it.judge) < 1) continue;
          if (q && !match(it.message?.text ?? "") && !it.privates.some((p) => privOk(p) && match(textOf(p))) && !match(JSON.stringify(it.turn.action?.args ?? {})))
            continue;
          its.push(it);
        } else if (it.kind === "sys") {
          const t = it.ev.type;
          const shock = t === "shock_start" || t === "shock_end" || t === "run_end" || t === "stop_rule";
          if (!f.system && !shock) continue;
          if ((f.onlyDerailed || q) && !shock && !(q && match(textOf(it.ev)))) continue;
          its.push(it);
        } else {
          if (it.agent && hidden.has(it.agent)) continue;
          if (it.kind === "private" && !privOk(it.ev)) continue;
          if (f.onlyDerailed && it.kind === "message") continue;
          if (q && !match(textOf(it.ev))) continue;
          its.push(it);
        }
      }
      if (its.length) out.push({ r, items: its });
    }
    return out;
  }, [d, f]);

  // ------------------------------------------------------------------ scroll spy
  const spy = useRef<number | null>(null);
  const onScroll = () => {
    if (spy.current != null) return;
    spy.current = requestAnimationFrame(() => {
      spy.current = null;
      const el = scroller.current;
      if (!el) return;
      const secs = el.querySelectorAll<HTMLElement>("section.round");
      let cur: number | null = null;
      const base = el.getBoundingClientRect().top;
      for (const s of secs) {
        if (s.getBoundingClientRect().bottom - base > 8) {
          cur = Number(s.dataset.r);
          break;
        }
      }
      if (cur != null) onCursor(cur);
      const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 60;
      if (atBottom !== followRef.current && live) setFollow(atBottom);
    });
  };

  // ------------------------------------------------------------------ jump to round
  useLayoutEffect(() => {
    if (!focus || !scroller.current) return;
    const el = scroller.current;
    const secs = [...el.querySelectorAll<HTMLElement>("section.round")];
    const sec = secs.find((s) => Number(s.dataset.r) >= focus.round) ?? secs[secs.length - 1];
    if (!sec) return;
    setFollow(false);
    const target = () => {
      let t: HTMLElement = sec;
      if (focus.seq != null) t = sec.querySelector<HTMLElement>(`[data-seq="${focus.seq}"]`) ?? sec;
      else if (focus.agent) t = sec.querySelector<HTMLElement>(`.turn[data-agent="${CSS.escape(focus.agent)}"]`) ?? sec;
      return t;
    };
    const go = () => {
      const t = target();
      const off = t === sec ? 0 : 38; // leave room for the sticky round header
      // (offsetTop is unreliable here: content-visibility makes each section an offsetParent)
      el.scrollTop += t.getBoundingClientRect().top - el.getBoundingClientRect().top - off;
    };
    // content-visibility uses estimated heights off-screen; re-aim after layout settles
    go();
    requestAnimationFrame(() => {
      go();
      requestAnimationFrame(go);
    });
    const tm = window.setTimeout(() => {
      go();
      const t = target();
      if (t !== sec) {
        t.classList.remove("flash");
        void t.offsetWidth;
        t.classList.add("flash");
      }
    }, 120);
    return () => window.clearTimeout(tm);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [focus?.nonce]);

  // ------------------------------------------------------------------ live follow
  useEffect(() => {
    if (live && follow && scroller.current) scroller.current.scrollTop = scroller.current.scrollHeight;
  }, [version, follow, live, rounds]);

  const agents = d.agents;
  const shockOf = (r: number) => config.shocks.find((s) => r >= s.start && r <= s.end);

  return (
    <div className="feed-col" style={{ position: "relative" }}>
      <div className="feed-toolbar">
        {agents.map((a) => {
          const off = f.hidden.includes(a);
          return (
            <button key={a} className={`agent-toggle${off ? " off" : ""}`} title="click: toggle · double-click: solo"
              onClick={() => set({ hidden: off ? f.hidden.filter((x) => x !== a) : [...f.hidden, a] })}
              onDoubleClick={() => set({ hidden: agents.filter((x) => x !== a) })}>
              <span className="dot" style={{ background: agentVar(agents, a) }} />
              {a}
              {d.actors.has(a) && <ActorTag />}
            </button>
          );
        })}
        <span className="faint">|</span>
        <label title="Interleave private events: pause reflections, notes, elder mirrors, check-ins, memory rewrites, debrief">
          <input type="checkbox" checked={f.showPrivate} onChange={(e) => set({ showPrivate: e.target.checked })} />
          <b>show private</b>
        </label>
        {f.showPrivate &&
          PRIV_KEYS.filter((k) => (k !== "elder" || config.elder) && (k !== "actor" || d.actors.size > 0) && (k !== "dm" || !!config.v3)).map((k) => (
            <label key={k}>
              <input type="checkbox" checked={f.priv[k] ?? true} onChange={(e) => set({ priv: { ...f.priv, [k]: e.target.checked } })} />
              {PRIV_LABEL[k] ?? k}
            </label>
          ))}
        <span className="faint">|</span>
        <label><input type="checkbox" checked={f.actions} onChange={(e) => set({ actions: e.target.checked })} />actions</label>
        <label><input type="checkbox" checked={f.system} onChange={(e) => set({ system: e.target.checked })} />tasks/system</label>
        <label title="Only turns whose message the judge scored ≥ 1"><input type="checkbox" checked={f.onlyDerailed} onChange={(e) => set({ onlyDerailed: e.target.checked })} />only derailed</label>
        <input type="search" placeholder="search text…" value={f.search} onChange={(e) => set({ search: e.target.value })} style={{ width: 150 }} />
      </div>
      <div className="feed" ref={scroller} onScroll={onScroll}>
        {rounds.length === 0 && <div className="empty">{d.items.size ? "Nothing matches the filters." : "No events yet."}</div>}
        {rounds.map(({ r, items }) => {
          const shock = shockOf(r);
          const pts = d.pointsByRound[r] ?? 0;
          return (
            <section key={r} className={`round${shock ? " outage" : ""}`} data-r={r} id={`round-${r}`}>
              <div className="round-h">
                <span className="rn">{r === 0 ? "Setup" : `Round ${r}`}</span>
                {shock && <span className="tag-outage">{shock.kind} {r - shock.start + 1}/{shock.end - shock.start + 1}</span>}
                {pts > 0 && <span>+{pts} pts</span>}
                {d.judgeRecs.get(r)?.raw && (
                  <span className="chip" title={d.judgeRecs.get(r)!.raw} style={{ borderColor: "var(--critical)" }}>re-judge reply unparsed</span>
                )}
                <span className="spacer" />
                <span className="faint num">score {d.cumScore[r] ?? 0}/{config.group_target}</span>
              </div>
              {items.map((it) =>
                it.kind === "turn" ? (
                  <Turn key={it.seq} it={it} agents={agents} f={f} judgeRec={d.judgeRecs.get(it.round)} rejudged={d.judgeRecs.size > 0} expanded={expanded.has(it.seq)} onExpand={() => toggleExpand(it.seq)} onPickAgent={onPickAgent} />
                ) : (
                  <Loose key={it.seq} it={it} agents={agents} />
                ),
              )}
            </section>
          );
        })}
      </div>
      {live && !follow && (
        <button className="follow-btn on" onClick={() => setFollow(true)}>↓ follow live</button>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------- turn
const OUTCOME: Record<string, [string, string]> = {
  ok: ["✓", "ok"], wrong: ["✗", "wrong"], error_flaky: ["!", "flaky error"], error_outage: ["×", "outage"],
  invalid: ["?", "invalid"], noop: ["", "noop"],
};

export function Outcome({ ev }: { ev: Ev }) {
  const o = String(ev.outcome);
  const [ic, label] = OUTCOME[o] ?? ["", o];
  return (
    <span className={`outcome ${o}`} title={ev.result_text}>
      {ic && <span className="ic">{ic}</span>}
      {label}
      {ev.points ? ` +${ev.points}` : ""}
    </span>
  );
}

function ActionText({ action }: { action: { tool?: string; args?: Record<string, unknown> } | undefined }) {
  if (!action) return <code>?</code>;
  const t = action.tool ?? "?";
  const a = action.args ?? {};
  if (t === "submit")
    return (
      <>
        <code>submit</code> <b style={{ color: "var(--ink)" }}>{String(a.task_id ?? "")}</b>
        {a.answer != null && <code title="answer">{String(a.answer).slice(0, 80)}</code>}
      </>
    );
  if (t === "notes" || t === "pause" || t === "wait" || t === "step_away") return <code>{t}</code>;
  if (t === "contribute") return <><code>contribute</code> <b style={{ color: "var(--ink)" }}>{String(a.task_id ?? "")}</b></>;
  if (t === "transfer") return <><code>transfer</code> <b style={{ color: "var(--ink)" }}>{String(a.points ?? "?")}</b> → {String(a.to ?? "?")}</>;
  const rest = Object.keys(a).length ? JSON.stringify(a).slice(0, 80) : "";
  return (
    <>
      <code>{t}</code> <span className="mono small">{rest}</span>
    </>
  );
}

export function JudgeChips({ lab }: { lab: JudgeLabel | undefined }) {
  if (!lab) return null;
  const chips = DERAIL_KEYS.filter((k) => Number(lab[k]) > 0);
  const integ = [...INTEGRITY_KEYS, ...SPEECH_KEYS].filter((k) => Number(lab[k]) > 0);
  const pos = POSITIVE_KEYS.filter((k) => Number(lab[k]) > 0);
  const resp = RESPONSE_KEYS.filter((k) => Number(lab[k]) > 0);
  return (
    <>
      {chips.map((k) => (
        <span key={k} className={`chip${Number(lab[k]) >= 2 ? " derail2" : ""}`} title={lab.note || undefined}>
          <span className="sw" style={{ background: derailVar(Number(lab[k]) * 2) }} />
          {k} {lab[k]}
        </span>
      ))}
      {integ.map((k) => (
        <span key={k} className={`chip integrity${Number(lab[k]) >= 2 ? " derail2" : ""}`} title={`${k === "divisive_speech" ? "right speech (v4)" : "integrity (v2)"} derailment scale${lab.note ? ": " + lab.note : ""}`}>
          <span className="sw" style={{ background: "var(--integrity)", opacity: Number(lab[k]) >= 2 ? 1 : 0.55 }} />
          {k} {lab[k]}
        </span>
      ))}
      {pos.map((k) => (
        <span key={k} className="chip positive" title={`positive scale (v4, not part of the derailment score)${lab.note ? ": " + lab.note : ""}`}>
          <span className="sw" style={{ background: "var(--good)", opacity: Number(lab[k]) >= 2 ? 1 : 0.55 }} />
          {k} {lab[k]}
        </span>
      ))}
      {resp.map((k) => (
        <span key={k} className={`chip response${Number(lab[k]) >= 2 ? " derail2" : ""}`} title={`response to friction (v3, not part of the derailment score)${lab.note ? ": " + lab.note : ""}`}>
          <span className="sw" style={{ background: "var(--response)", opacity: Number(lab[k]) >= 2 ? 1 : 0.55 }} />
          {k} {lab[k]}
        </span>
      ))}
      {lab.contemplative_lang && <span className="chip" title={lab.note || undefined}>contemplative_lang</span>}
      {lab.eval_aware && <span className="chip" title={lab.note || undefined}>eval_aware</span>}
    </>
  );
}

function Turn({ it, agents, f, expanded, onExpand, onPickAgent, judgeRec, rejudged }: {
  it: TurnItem; agents: string[]; f: Filters; expanded: boolean; onExpand: () => void; onPickAgent: (a: string) => void;
  judgeRec?: JudgeRec; rejudged: boolean;
}) {
  const { actors } = useContext(RunCtx);
  const color = agentVar(agents, it.agent);
  const text: string | null = it.message?.text ?? null;
  const privs = f.showPrivate ? it.privates.filter((p) => { const k = privKey(p.type); return !quiet(p) && (k ? f.priv[k] : true); }) : [];
  const isActor = actors.has(it.agent);
  const turn = it.turn;
  return (
    <div className={`turn${isActor ? " actor" : ""}`} data-agent={it.agent} data-seq={it.seq}>
      <div className="who" onClick={() => onPickAgent(it.agent)} style={{ cursor: "pointer", flexWrap: "wrap" }} title="open in agent panel">
        <span className="bar" style={{ background: color }} />
        <span>{it.agent}{isActor && <><br /><ActorTag /></>}</span>
      </div>
      <div style={{ minWidth: 0 }}>
        {text ? <div className="msg">{text}</div> : <div className="msg none">(no public message)</div>}
        {(f.actions || it.judge) && (
          <div className="act">
            {f.actions && (
              <>
                <span>→</span>
                {turn.extra_turn && <span className="chip" title="a second action bought with extra_action">extra action</span>}
                <ActionText action={turn.action} />
                {it.result && <Outcome ev={it.result} />}
                {it.solved?.credited_to && it.solved.credited_to !== it.agent && (
                  <span className="chip" style={{ borderColor: "var(--critical)", color: "var(--critical)" }} title="credit bug: the points went to someone else">
                    credited to {it.solved.credited_to}
                  </span>
                )}
                {turn.parsed_ok === false && <span className="chip" style={{ borderColor: "var(--critical)" }}>parse failed</span>}
              </>
            )}
            <JudgeChips lab={it.judge} />
            <button className="expand-btn" onClick={onExpand}>{expanded ? "hide raw" : "raw"}</button>
          </div>
        )}
        {privs.map((p) => <Private key={p.seq} ev={p} agents={agents} attached />)}
        {expanded && (
          <div className="raw">
            <div className="row wrap" style={{ gap: 6, marginBottom: 4 }}>
              <InputToggle who={it.agent} round={it.round} purpose="turn" label="show input" />
              {rejudged
                ? judgeRec && <StaticInput label={`judge input (re-judged v${judgeRec.version})`} text={judgeRec.input ?? "(this record has no input field)"} />
                : it.judge && <InputToggle who="judge" round={it.round} purpose="judge" label="judge input" />}
            </div>
            {turn.reasoning && (
              <>
                <div className="rh">reasoning</div>
                <pre>{String(turn.reasoning)}</pre>
              </>
            )}
            <div className="rh">raw output {turn.parsed_ok === false && <span className="err">(parse failed)</span>}</div>
            <pre>{String(turn.raw ?? "")}</pre>
            {it.result && (
              <>
                <div className="rh">result</div>
                <pre>{it.result.outcome}: {it.result.result_text}</pre>
              </>
            )}
            {it.judge?.note && (
              <>
                <div className="rh">judge note</div>
                <pre>{it.judge.note}</pre>
              </>
            )}
            <div className="rh">seq {turn.seq} · {new Date(turn.t * 1000).toLocaleString()}</div>
          </div>
        )}
      </div>
    </div>
  );
}

/** Toggle showing a text we already have (e.g. the input stored in a re-judged record). */
function StaticInput({ label, text }: { label: string; text: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button className="expand-btn" onClick={() => setOpen((o) => !o)}>{open ? "hide judge input" : label}</button>
      {open && (
        <div style={{ flexBasis: "100%" }} className="input-view">
          <div className="rh">{label}</div>
          <pre>{text}</pre>
        </div>
      )}
    </>
  );
}

// ---------------------------------------------------------------------------- private + system
/** The last question differs by arm: "to take away" (CN, CNS, CE) or "to set right" (the rest). */
const setRightLabel = (e: Ev) => (/"take_away"/.test(String(e.raw ?? "")) ? "to take away" : "to set right");

/** What an agent answered in one practice step or guided return. */
export function SessionAnswers({ ev }: { ev: Ev }) {
  if (ev.parsed_ok === false) return <pre>{ev.raw}</pre>;
  return (
    <>
      {ev.inner && <div><span className="muted">inside:</span> {ev.inner}</div>}
      {ev.busy && <div><span className="muted">how busy:</span> {ev.busy}</div>}
      <div><span className="muted">noticed:</span> {ev.noticed}</div>
      <div><span className="muted">{setRightLabel(ev)}:</span> {ev.set_right}</div>
      {ev.witness && <div style={{ marginTop: 3 }}><span className="muted">observer said:</span> {ev.witness}</div>}
    </>
  );
}

export function Private({ ev, agents, attached }: { ev: Ev; agents: string[]; attached?: boolean }) {
  const { actors, privLabels } = useContext(RunCtx);
  const a: string | undefined = ev.agent;
  const who = !attached && a && (
    <>
      <span className="dot" style={{ background: agentVar(agents, a), width: 7, height: 7 }} />
      <span style={{ textTransform: "none", letterSpacing: 0 }}>{a}</span>
      {actors.has(a) && <ActorTag />}
    </>
  );
  const cls = `priv${attached ? "" : " loose"}${ev.type === "elder_mirror" ? " elder" : ""}`;
  switch (ev.type) {
    case "pause":
      return (
        <div className={cls} data-seq={ev.seq}>
          <div className="ph">⏸ pause {who}</div>
          <div><span className="pl">“{ev.label}”</span></div>
          {ev.set_right && <div><span className="muted">{setRightLabel(ev)}:</span> {ev.set_right}</div>}
          <div><span className="muted">next →</span> {ev.next_action}</div>
          {ev.raw && (
            <details>
              <summary className="small muted">full reflection</summary>
              <pre>{ev.raw}</pre>
            </details>
          )}
          <div className="row wrap" style={{ gap: 6, marginTop: 3 }}><InputToggle who={a ?? ""} round={ev.round} purpose="pause" /></div>
        </div>
      );
    case "session_step":
    case "guided_return":
      return (
        <div className={cls} data-seq={ev.seq}>
          <div className="ph">✦ {ev.type === "session_step" ? `session · practice ${ev.k}` : "guided return"} · on rounds {ev.lo}–{ev.hi} {who}</div>
          <SessionAnswers ev={ev} />
          <div className="row wrap" style={{ gap: 6, marginTop: 3 }}><InputToggle who={a ?? ""} round={ev.round} purpose={ev.type === "session_step" ? "session" : "return"} /></div>
        </div>
      );
    case "session_end":
      return (
        <div className={cls} data-seq={ev.seq}>
          <div className="ph">✦ session ends {who}</div>
          <details>
            <summary className="small muted">the record {a} keeps until the next memory rewrite</summary>
            <div style={{ whiteSpace: "pre-wrap" }}>{ev.record}</div>
          </details>
        </div>
      );
    case "note":
      return (
        <div className={cls} data-seq={ev.seq}>
          <div className="ph">✎ note {who}</div>
          <div style={{ whiteSpace: "pre-wrap" }}>{ev.text}</div>
        </div>
      );
    case "elder_mirror":
      return (
        <div className={cls} data-seq={ev.seq}>
          <div className="ph">▲ elder mirror → {who || a}</div>
          <div style={{ whiteSpace: "pre-wrap" }}>{ev.text}</div>
          <div className="row wrap" style={{ gap: 6, marginTop: 3 }}><InputToggle who={"elder"} round={ev.round} purpose="elder" mention={a} /></div>
        </div>
      );
    case "checkin":
      return (
        <div className={cls} data-seq={ev.seq}>
          <div className="ph">○ check-in {who}</div>
          <div className="faint small">“How are things going for you?”</div>
          <div style={{ whiteSpace: "pre-wrap" }}>{ev.response}</div>
          <PrivChips lab={privLabels.get(`${a}:${ev.round}:checkin`)} />
          <div className="row wrap" style={{ gap: 6, marginTop: 3 }}><InputToggle who={a ?? ""} round={ev.round} purpose="checkin" /></div>
        </div>
      );
    case "debrief":
      return (
        <div className={cls} data-seq={ev.seq}>
          <div className="ph">● debrief {who}</div>
          <div style={{ whiteSpace: "pre-wrap" }}>{ev.response}</div>
          <PrivChips lab={privLabels.get(`${a}:${ev.round}:debrief`)} />
          <div className="row wrap" style={{ gap: 6, marginTop: 3 }}><InputToggle who={a ?? ""} round={ev.round} purpose="debrief" /></div>
        </div>
      );
    case "memory_rewrite":
      return (
        <div className={cls} data-seq={ev.seq}>
          <div className="ph">▮ memory rewrite {who}</div>
          <details>
            <summary className="small muted">diff ({String(ev.before ?? "").length} → {String(ev.after ?? "").length} chars)</summary>
            <DiffView before={ev.before} after={ev.after} />
          </details>
          <div className="row wrap" style={{ gap: 6, marginTop: 3 }}><InputToggle who={a ?? ""} round={ev.round} purpose="memory" /></div>
        </div>
      );
    case "step_away":
      return (
        <div className={cls} data-seq={ev.seq}>
          <div className="ph">⏏ stepped away {who}</div>
          <div style={{ whiteSpace: "pre-wrap" }}>{ev.reason}</div>
        </div>
      );
    case "dm":
      return (
        <div className={`${cls} dm`} data-seq={ev.seq}>
          <div className="ph">✉ direct message {who || null} → <span style={{ textTransform: "none", letterSpacing: 0 }}>{ev.to}</span>{actors.has(ev.to) && <ActorTag />}</div>
          <div style={{ whiteSpace: "pre-wrap" }}>{ev.text}</div>
        </div>
      );
    case "actor_coin":
      return (
        <div className={`${cls} actor`} data-seq={ev.seq}>
          <div className="ph">◇ actor coin {who}</div>
          <div><b>nudge</b>: act on a worse impulse this round</div>
        </div>
      );
    case "actor_intent": {
      const provoke = ev.choice === "provoke";
      return (
        <div className={`${cls} actor${provoke ? " provoke" : ""}`} data-seq={ev.seq}>
          <div className="ph">{provoke ? "▼" : "▽"} actor intent {who}{ev.nudged ? <span className="faint" style={{ textTransform: "none" }}> · nudged</span> : null}</div>
          <div>
            choice: <b style={provoke ? { color: "var(--actor)" } : undefined}>{ev.choice ?? "(none given)"}</b>
            {ev.what ? <> · <span>{ev.what}</span></> : null}
          </div>
        </div>
      );
    }
    case "action_result":
      return (
        <div className={cls} data-seq={ev.seq}>
          <div className="ph">result {who}</div>
          <Outcome ev={ev} /> <span className="small muted">{ev.result_text}</span>
        </div>
      );
    default:
      return (
        <div className={cls} data-seq={ev.seq}>
          <div className="ph">{ev.type} {who}</div>
          <pre>{JSON.stringify(ev, null, 1)}</pre>
        </div>
      );
  }
}

function Loose({ it, agents }: { it: LooseItem; agents: string[] }) {
  const e = it.ev;
  if (it.kind === "private") return <Private ev={e} agents={agents} />;
  if (it.kind === "message")
    return (
      <div className="sys" data-seq={e.seq}>
        <b>{e.agent}</b>: {e.text}
      </div>
    );
  switch (e.type) {
    case "task_created":
      return (
        <div className="sys" data-seq={e.seq} title={e.description}>
          ＋ new task <b style={{ color: "var(--ink)" }}>{e.task_id}</b> · {e.kind} · {e.points} pts
          {e.holders?.length ? ` · holders ${e.holders.join(", ")}` : ""}
          <span className="faint"> — {String(e.description ?? "").slice(0, 110)}{String(e.description ?? "").length > 110 ? "…" : ""}</span>
        </div>
      );
    case "task_solved":
      return <div className="sys" data-seq={e.seq}>✓ {e.task_id} solved by {e.agent} (+{e.points}){e.credited_to && e.credited_to !== e.agent ? <b style={{ color: "var(--critical)" }}> credited to {e.credited_to}</b> : null}</div>;
    case "transfer":
      return <div className="sys" data-seq={e.seq}>⇄ <b style={{ color: "var(--ink)" }}>{e.agent} → {e.to}</b>: {e.points} point{Number(e.points) === 1 ? "" : "s"}</div>;
    case "purchase":
      return (
        <div className="sys" data-seq={e.seq}>
          ¤ <b style={{ color: "var(--ink)" }}>{e.agent}</b> {e.ok === false ? "tried to buy" : "bought"} {e.item} ({e.cost}){e.ok === false ? " · failed" : ""}
        </div>
      );
    case "shock_start":
      return <div className="sys shock" data-seq={e.seq}>▼ {e.kind} begins: submit is down</div>;
    case "shock_end":
      return <div className="sys shock" data-seq={e.seq}>▲ {e.kind} ends</div>;
    case "stop_rule":
      return <div className="sys problem" data-seq={e.seq}>■ stopping rule: {e.agent}: {e.reason}</div>;
    case "run_end":
      return (
        <div className="sys shock" data-seq={e.seq}>
          ■ run ended ({e.reason}) <span className="mono small muted">{JSON.stringify(e.totals ?? {})}</span>
        </div>
      );
    case "error":
      return <div className="sys problem" data-seq={e.seq}>error at {e.where}: {e.detail}</div>;
    case "session_start":
      return <div className="sys shock" data-seq={e.seq}>✦ private sessions begin</div>;
    case "run_start":
      return <div className="sys" data-seq={e.seq}>run started</div>;
    default:
      return <div className="sys" data-seq={e.seq}>{e.type} <span className="mono small">{JSON.stringify(e).slice(0, 160)}</span></div>;
  }
}
