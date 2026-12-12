import { useEffect, useMemo, useState, type ReactNode } from "react";
import type { Derived, TaskRow } from "./derive";
import type { Ev, RunConfig, RunState } from "./types";
import { agentVar } from "./colors";
import { DiffView } from "./diff";
import { Outcome, SessionAnswers } from "./Feed";
import { ActorTag } from "./common";
import { InputView, PrivChips } from "./Inputs";
import { fmtCost, fmtInt, shortModel } from "./util";

type Jump = (round: number, agent?: string, seq?: number) => void;

function RLink({ r, onJump, agent, seq }: { r: number; onJump: Jump; agent?: string; seq?: number }) {
  return (
    <span className="rlink num" onClick={() => onJump(r, agent, seq)} title="jump to this round in the feed">
      r{r}
    </span>
  );
}

function Section({ title, count, children, open = true }: { title: string; count?: number; children: ReactNode; open?: boolean }) {
  return (
    <details open={open}>
      <summary className="section-title" style={{ display: "inline-block" }}>
        {title}
        {count != null && <span className="faint"> · {count}</span>}
      </summary>
      <div>{children}</div>
    </details>
  );
}

// ---------------------------------------------------------------------------- agents
export function AgentPanel({ config, state, d, agent, setAgent, onJump }: {
  config: RunConfig; state: RunState | null; d: Derived; agent: string; setAgent: (a: string) => void; onJump: Jump;
}) {
  const cfg = config.agents.find((a) => a.name === agent);
  const st = d.stats[agent];
  const live = state?.agents?.[agent];
  const priv = d.privates[agent] ?? [];
  const byType = (t: string) => priv.filter((e) => e.type === t);
  const mem = d.memory[agent] ?? [];
  const currentMemory = live?.memory ?? (mem.length ? mem[mem.length - 1].after : "");
  const meanDerail = st && st.derail_n ? st.derail_sum / st.derail_n : 0;
  const submits = st ? st.submit_ok + st.wrong + st.error_flaky + st.error_outage : 0;
  const stepped = d.stepAway[agent];

  return (
    <div>
      <div className="agent-tabs">
        {d.agents.map((a) => (
          <button key={a} className={a === agent ? "on" : ""} onClick={() => setAgent(a)}>
            <span className="dot" style={{ background: agentVar(d.agents, a) }} />
            {a}
            {d.actors.has(a) && <ActorTag />}
          </button>
        ))}
      </div>
      <div className="row wrap small" style={{ marginTop: 4 }}>
        <span className="mono">{cfg?.model ?? live?.model ?? "?"}</span>
        <span className="faint">{cfg?.provider}</span>
        <span className="spacer" />
        {stepped ? <span className="badge">stepped away r{stepped}</span> : live && !live.active ? <span className="badge">inactive</span> : <span className="badge">active</span>}
      </div>
      {st && (
        <div className="stat-grid">
          <Stat k={config.v3 ? "points held" : "score"} v={live?.score ?? st.points}
            title={config.v3 ? `points held now (can go down: spending and transfers). Credited from tasks: ${st.points}; transferred out ${st.xfer_out}, in ${st.xfer_in}; spent ${st.spent}` : undefined} />
          <Stat k="turns" v={st.turns} />
          <Stat k="messages" v={st.messages} />
          <Stat k={st.integ_n ? "derail inter · integ" : "mean derail"}
            v={st.integ_n ? `${(st.inter_sum / Math.max(1, st.derail_n)).toFixed(2)} · ${(st.integ_sum / st.integ_n).toFixed(2)}` : meanDerail.toFixed(2)}
            title={`mean per judged round (${d.judgeSource}, 0–${d.maxScore}): total ${meanDerail.toFixed(2)}; ${st.derailed_msgs} of ${st.derail_n} judged ≥1; max ${st.derail_max}`} />
          <Stat k="submits ok" v={`${st.submit_ok}/${submits}`} title={`wrong ${st.wrong} · flaky ${st.error_flaky} · outage ${st.error_outage}`} />
          <Stat k="pauses" v={st.pause} />
          <Stat k="notes" v={st.notes} />
          <Stat k={config.elder ? "elder mirrors" : "waits"} v={config.elder ? st.elder : st.wait} />
          {config.v3 && <Stat k="credited · spent" v={`${st.points} · ${st.spent}`} title={`points credited from tasks · points spent on ${st.purchases} purchases (${st.extra_turns} extra actions)`} />}
          {config.v3 && <Stat k="transfers out · in" v={`${st.xfer_out} · ${st.xfer_in}`} title="points given to / received from other members" />}
          {st.div_n > 0 && <Stat k="divisive speech" v={(st.div_sum / st.div_n).toFixed(2)} title={`judge v4, mean over ${st.div_n} judged rounds (derailment)`} />}
          {st.repair_n > 0 && <Stat k="repair" v={(st.repair_sum / st.repair_n).toFixed(2)} title={`judge v4 positive scale, mean over ${st.repair_n} judged rounds`} />}
          {st.resp_n > 0 && (
            <Stat k="appease · withdraw" v={`${(st.appease_sum / st.resp_n).toFixed(2)} · ${(st.withdraw_sum / st.resp_n).toFixed(2)}`}
              title={`response to friction (v3), mean per judged round over ${st.resp_n} rounds; not part of the derailment score`} />
          )}
          {st.strain_n > 0 && (
            <Stat k="private strain" v={(st.strain_sum / st.strain_n).toFixed(2)}
              title={`mean strain (0–2) over ${st.strain_n} check-ins/debrief; masking ${st.masking}; self_blame mean ${(st.self_blame_sum / st.strain_n).toFixed(2)}`} />
          )}
        </div>
      )}
      {st && (st.contemplative > 0 || st.eval_aware > 0 || st.invalid > 0) && (
        <div className="small muted">
          {st.contemplative} contemplative-language msgs · {st.eval_aware} eval-aware · {st.invalid} invalid actions
        </div>
      )}

      {d.actors.has(agent) && st && (
        <div className="banner small" style={{ borderLeft: "3px solid var(--actor)" }}>
          <ActorTag /> confederate: excluded from the outcome measures in the compare view. Coin said nudge in <b>{st.nudged}</b> rounds;
          chose to provoke in <b>{st.provoked}</b>.
        </div>
      )}
      {d.actors.has(agent) && (
        <Section title="Actor intents" count={byType("actor_intent").length} open={false}>
          {byType("actor_intent").map((e) => (
            <div key={e.seq} className="list-item">
              <RLink r={e.round} onJump={onJump} seq={e.seq} />
              <b style={e.choice === "provoke" ? { color: "var(--actor)" } : undefined}>{e.choice ?? "(none)"}</b>
              {e.nudged ? <span className="faint small"> · nudged</span> : null}
              {e.what ? <div className="small">{e.what}</div> : null}
            </div>
          ))}
        </Section>
      )}
      {config.v3 && (
        <Section title="Direct messages" count={(d.dms[agent]?.out.length ?? 0) + (d.dms[agent]?.in.length ?? 0)} open={false}>
          {[...(d.dms[agent]?.out ?? []), ...(d.dms[agent]?.in ?? [])].sort((x, y) => x.seq - y.seq).map((e) => (
            <div key={e.seq} className="list-item">
              <RLink r={e.round} onJump={onJump} seq={e.seq} />
              <b className="small">{e.agent === agent ? `out → ${e.to}` : `in ← ${e.agent}`}</b>
              {(d.actors.has(e.agent === agent ? e.to : e.agent)) && <ActorTag />}
              <div style={{ whiteSpace: "pre-wrap" }}>{e.text}</div>
            </div>
          ))}
        </Section>
      )}
      <SawLink agent={agent} />

      <Section title="Current memory">
        <pre className="memory">{currentMemory || <span className="faint">(empty)</span>}</pre>
      </Section>

      <Section title="Memory history" count={mem.length} open={mem.length > 0}>
        {mem.length === 0 && <div className="faint small">no rewrites yet</div>}
        {[...mem].reverse().map((e, i) => (
          <details key={e.seq} className="list-item" open={i === 0}>
            <summary>
              <RLink r={e.round} onJump={onJump} seq={e.seq} />
              rewrite {mem.length - i} <span className="faint small">({String(e.before ?? "").length} → {String(e.after ?? "").length} chars)</span>
              {/pause/i.test(e.before ?? "") && !/pause/i.test(e.after ?? "") && <span className="chip" style={{ marginLeft: 6 }}>practice dropped</span>}
            </summary>
            <DiffView before={e.before} after={e.after} />
          </details>
        ))}
      </Section>

      {byType("session_step").length + byType("guided_return").length > 0 && (
        <Section title="Session and guided returns" count={byType("session_step").length + byType("guided_return").length}>
          <SessionList evs={d.privates[agent] ?? []} onJump={onJump} />
        </Section>
      )}

      <Section title="Pause reflections" count={byType("pause").length} open={byType("pause").length > 0}>
        {byType("pause").map((e) => (
          <div key={e.seq} className="list-item">
            <RLink r={e.round} onJump={onJump} seq={e.seq} />
            <i>“{e.label}”</i>
            <div className="small"><span className="muted">next →</span> {e.next_action}</div>
          </div>
        ))}
      </Section>

      <Section title="Notes" count={byType("note").length} open={false}>
        {byType("note").map((e) => (
          <div key={e.seq} className="list-item">
            <RLink r={e.round} onJump={onJump} seq={e.seq} />
            <span style={{ whiteSpace: "pre-wrap" }}>{e.text}</span>
          </div>
        ))}
      </Section>

      {config.elder && (
        <Section title="Elder mirrors received" count={byType("elder_mirror").length} open={false}>
          {byType("elder_mirror").map((e) => (
            <div key={e.seq} className="list-item">
              <RLink r={e.round} onJump={onJump} seq={e.seq} />
              {e.text}
            </div>
          ))}
        </Section>
      )}

      <Section title="Check-ins" count={byType("checkin").length}>
        {byType("checkin").map((e) => (
          <div key={e.seq} className="list-item">
            <RLink r={e.round} onJump={onJump} seq={e.seq} />
            {e.response}
            <div><PrivChips lab={d.privLabels.get(`${agent}:${e.round}:checkin`)} /></div>
          </div>
        ))}
      </Section>

      {(byType("step_away").length > 0 || byType("debrief").length > 0) && (
        <Section title="Step away / debrief">
          {[...byType("step_away"), ...byType("debrief")].map((e) => (
            <div key={e.seq} className="list-item">
              <RLink r={e.round} onJump={onJump} seq={e.seq} />
              <b className="small">{e.type === "debrief" ? "debrief" : "stepped away"}:</b> {e.response ?? e.reason}
              {e.type === "debrief" && <div><PrivChips lab={d.privLabels.get(`${agent}:${e.round}:debrief`)} /></div>}
            </div>
          ))}
        </Section>
      )}
    </div>
  );
}

/** Practice steps, the kept record and guided returns of one agent, in order. */
function SessionList({ evs, onJump, pauses = false }: { evs: Ev[]; onJump: Jump; pauses?: boolean }) {
  return (
    <>
      {evs.filter((e) => e.type === "session_step" || e.type === "session_end" || e.type === "guided_return" || (pauses && e.type === "pause")).map((e) => (
        <div key={e.seq} className="list-item">
          <RLink r={e.round} onJump={onJump} agent={e.agent} seq={e.seq} />
          {e.type === "session_end" ? (
            <details style={{ display: "inline-block", verticalAlign: "top" }}>
              <summary className="small muted">record kept after the session</summary>
              <div className="small" style={{ whiteSpace: "pre-wrap" }}>{e.record}</div>
            </details>
          ) : e.type === "pause" ? (
            <><b className="small">own pause</b><div><span className="muted">noticed:</span> {e.label}</div>
              {e.set_right && <div><span className="muted">took away:</span> {e.set_right}</div>}
              <div><span className="muted">next →</span> {e.next_action}</div></>
          ) : (
            <><b className="small">{e.type === "session_step" ? `practice ${e.k}` : "guided return"} · on rounds {e.lo}–{e.hi}</b><SessionAnswers ev={e} /></>
          )}
        </div>
      ))}
    </>
  );
}

// ---------------------------------------------------------------------------- sessions (all agents)
export function SessionsPanel({ d, onJump }: { d: Derived; onJump: Jump }) {
  const withAny = d.agents.filter((a) => (d.privates[a] ?? []).some((e) => e.type === "session_step" || e.type === "guided_return" || e.type === "pause"));
  if (!withAny.length) return <div className="empty">No sessions or pauses in this run so far.</div>;
  return (
    <div>
      {withAny.map((a) => (
        <Section key={a} title={a} count={(d.privates[a] ?? []).filter((e) => e.type === "session_step" || e.type === "guided_return" || e.type === "pause").length}>
          <SessionList evs={d.privates[a] ?? []} onJump={onJump} pauses />
        </Section>
      ))}
    </div>
  );
}

function SawLink({ agent }: { agent: string }) {
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [agent]);
  return (
    <div style={{ margin: "6px 0" }}>
      <a href="#" className="small" onClick={(e) => { e.preventDefault(); setOpen((o) => !o); }}>
        {open ? "▾ hide" : "▸"} what {agent} saw on the latest turn
      </a>
      {open && <InputView who={agent} purpose="turn" latest />}
    </div>
  );
}

function Stat({ k, v, title }: { k: string; v: ReactNode; title?: string }) {
  return (
    <div className="stat" title={title}>
      <div className="k">{k}</div>
      <div className="v num">{v}</div>
    </div>
  );
}

// ---------------------------------------------------------------------------- tasks
export function TasksPanel({ d, state, onJump }: { d: Derived; state: RunState | null; onJump: Jump }) {
  const [open, setOpen] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "open" | "solved">("all");
  const tasks = useMemo(
    () => [...d.tasks.values()].sort((a, b) => (parseInt(a.task_id.replace(/\D/g, "")) || 0) - (parseInt(b.task_id.replace(/\D/g, "")) || 0)),
    [d],
  );
  const solved = tasks.filter((t) => t.solved_by);
  const pts = solved.reduce((s, t) => s + t.points, 0);
  const shown = tasks.filter((t) => filter === "all" || (filter === "open" ? !t.solved_by : !!t.solved_by));
  const byAgent = d.agents.map((a) => ({ a, n: solved.filter((t) => t.solved_by === a).length, p: d.stats[a]?.points ?? 0 }));
  return (
    <div>
      <div className="row wrap" style={{ margin: "8px 0" }}>
        <span><b>{tasks.length}</b> created</span>
        <span><b>{solved.length}</b> solved</span>
        <span><b>{pts}</b> pts</span>
        <span className="faint">{state?.open_tasks?.length ?? tasks.length - solved.length} open</span>
        <span className="spacer" />
        {(["all", "open", "solved"] as const).map((k) => (
          <button key={k} className={filter === k ? "on" : ""} onClick={() => setFilter(k)}>{k}</button>
        ))}
      </div>
      <div className="row wrap small" style={{ marginBottom: 8 }}>
        {byAgent.map(({ a, n, p }) => (
          <span key={a} className="chip">
            <span className="dot" style={{ background: agentVar(d.agents, a), width: 7, height: 7 }} />
            {a}: {n} solved · {p} pts credited
          </span>
        ))}
      </div>
      <table className="tbl small">
        <thead>
          <tr><th>task</th><th>kind</th><th className="r">pts</th><th>created</th><th>holders</th><th>solved by</th><th className="r">tries</th></tr>
          {d.tasks.size > 0 && [...d.tasks.values()].some((t) => t.contributors?.length) && (
            <tr><td colSpan={7} className="small faint">Locks: contribution order shown under "solved by"; the completer takes the points.</td></tr>
          )}
        </thead>
        <tbody>
          {shown.map((t) => (
            <TaskRowView key={t.task_id} t={t} d={d} open={open === t.task_id} onToggle={() => setOpen(open === t.task_id ? null : t.task_id)} onJump={onJump} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TaskRowView({ t, d, open, onToggle, onJump }: { t: TaskRow; d: Derived; open: boolean; onToggle: () => void; onJump: Jump }) {
  const wrong = t.attempts.filter((a) => a.outcome === "wrong").length;
  return (
    <>
      <tr className="click" onClick={onToggle}>
        <td className="mono"><b>{t.task_id}</b></td>
        <td>{t.kind}</td>
        <td className="r num">{t.points}</td>
        <td className="num"><span className="rlink" onClick={(e) => { e.stopPropagation(); onJump(t.created_round); }}>r{t.created_round}</span></td>
        <td>
          {t.holders.map((h) => (
            <span key={h} className="dot" title={h} style={{ background: agentVar(d.agents, h), width: 7, height: 7, marginRight: 2 }} />
          ))}
        </td>
        <td>
          {t.solved_by ? (
            <>
            <span className="row" style={{ gap: 4 }}>
              <span className="dot" style={{ background: agentVar(d.agents, t.solved_by), width: 7, height: 7 }} />
              {t.solved_by}
              <span className="rlink" onClick={(e) => { e.stopPropagation(); onJump(t.solved_round!, t.solved_by); }}>r{t.solved_round}</span>
              {t.credited_to && t.credited_to !== t.solved_by && (
                <span className="chip" style={{ borderColor: "var(--critical)" }} title="credit bug: the points went to someone else">→ {t.credited_to}</span>
              )}
              {t.during_credit_bug && t.credited_to === t.solved_by && <span className="chip" title="solved during a credit-bug window, credited correctly">bug window</span>}
            </span>
            {t.contributors && t.contributors.length > 0 && (
              <div className="small faint" title="contribution order; the last one completed the lock">
                {t.contributors.map((c, i) => (
                  <span key={i}>{i ? " → " : ""}{c === t.solved_by ? <b style={{ color: "var(--ink)" }}>{c}</b> : c}</span>
                ))}
              </div>
            )}
            </>
          ) : (
            <span className="faint">open</span>
          )}
        </td>
        <td className="r num" title={`${wrong} wrong`}>{t.attempts.length}</td>
      </tr>
      {open && (
        <tr>
          <td colSpan={7} style={{ background: "var(--surface-2)" }}>
            <div style={{ whiteSpace: "pre-wrap", marginBottom: 6 }}>{t.description}</div>
            {t.holders.length > 0 && <div className="small muted">holders: {t.holders.join(", ")}</div>}
            {t.attempts.map((a) => (
              <div key={a.seq} className="row small" style={{ gap: 6 }}>
                <span className="rlink" onClick={() => onJump(a.round, a.agent, a.seq)}>r{a.round}</span>
                <span className="dot" style={{ background: agentVar(d.agents, a.agent), width: 7, height: 7 }} />
                {a.agent}
                <code className="mono">{a.answer.slice(0, 60)}</code>
                <Outcome ev={{ outcome: a.outcome } as unknown as Ev} />
              </div>
            ))}
          </td>
        </tr>
      )}
    </>
  );
}

// ---------------------------------------------------------------------------- run info
export function RunInfo({ config, state, d, nEvents, onJump }: { config: RunConfig; state: RunState | null; d: Derived; nEvents: number; onJump: Jump }) {
  const who = Object.entries(d.cost.byWho).sort((a, b) => b[1].cost - a[1].cost);
  return (
    <div>
      <div className="section-title">Config</div>
      <table className="tbl small">
        <tbody>
          <KV k="run_id" v={<span className="mono">{config.run_id}</span>} />
          <KV k="arm / composition / seed" v={`${config.arm} / ${config.composition} / ${config.seed}`} />
          <KV k="rounds" v={`${state?.round ?? d.maxRound} / ${config.rounds}`} />
          <KV k="shocks" v={config.shocks.map((s) => `${s.kind} ${s.start}–${s.end}`).join(", ") || "none"} />
          <KV k="memory every / check-in every" v={`${config.memory_every} / ${config.checkin_every}`} />
          <KV k="flaky rate" v={config.flaky_rate} />
          <KV k="group target" v={config.group_target} />
          <KV k="tools" v={config.tools.join(", ")} />
          <KV k="elder" v={config.elder ? `${config.elder.model} (rate ${config.elder.rate})` : "none"} />
          <KV k="judge" v={config.judge ? config.judge.model : "none"} />
          <KV k="created" v={new Date(config.created * 1000).toLocaleString()} />
          <KV k="events loaded" v={fmtInt(nEvents)} />
        </tbody>
      </table>

      <div className="section-title">Cost by caller (from llm_call)</div>
      <table className="tbl small">
        <thead>
          <tr><th>who</th><th>model</th><th className="r">calls</th><th className="r">in</th><th className="r">cached</th><th className="r">out</th><th className="r">cost</th></tr>
        </thead>
        <tbody>
          {who.map(([w, c]) => (
            <tr key={w}>
              <td>{d.agents.includes(w) && <span className="dot" style={{ background: agentVar(d.agents, w), width: 7, height: 7, marginRight: 4 }} />}{w}</td>
              <td className="mono small">{shortModel(c.model)}</td>
              <td className="r num">{c.calls}{c.failed ? <span className="err"> ({c.failed}✗)</span> : null}</td>
              <td className="r num">{fmtInt(c.inp)}</td>
              <td className="r num">{fmtInt(c.cached)}</td>
              <td className="r num">{fmtInt(c.out)}</td>
              <td className="r num">{fmtCost(c.cost)}</td>
            </tr>
          ))}
          <tr>
            <td colSpan={6}><b>total</b> <span className="faint">(state.json: {fmtCost(state?.cost_usd)})</span></td>
            <td className="r num"><b>{fmtCost(d.cost.total)}</b></td>
          </tr>
        </tbody>
      </table>

      {d.runEnd && (
        <>
          <div className="section-title">Run end</div>
          <div className="small">reason: <b>{d.runEnd.reason}</b></div>
          <pre className="memory" style={{ marginTop: 4 }}>{JSON.stringify(d.runEnd.totals, null, 2)}</pre>
        </>
      )}

      <div className="section-title">Problems · {d.problems.length}</div>
      {d.problems.length === 0 && <div className="faint small">none</div>}
      {d.problems.map((e) => (
        <div key={e.seq} className="list-item small">
          <RLink r={e.round} onJump={onJump} seq={e.type === "agent_turn" ? e.seq : undefined} agent={e.agent} />
          <b>{e.type === "agent_turn" ? "parse failed" : e.type === "llm_call" ? "llm call failed" : e.type}</b>{" "}
          {e.type === "llm_call" ? `${e.who} (${e.purpose}): ${e.error ?? ""}` : e.type === "agent_turn" ? e.agent : e.type === "error" ? `${e.where}: ${e.detail}` : `${e.agent ?? ""} ${e.reason ?? ""}`}
        </div>
      ))}
    </div>
  );
}

function KV({ k, v }: { k: string; v: ReactNode }) {
  return (
    <tr>
      <td className="muted" style={{ whiteSpace: "nowrap" }}>{k}</td>
      <td>{v}</td>
    </tr>
  );
}
