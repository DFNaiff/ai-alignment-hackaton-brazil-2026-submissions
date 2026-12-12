import { createContext, useContext, useEffect, useState } from "react";
import { api } from "./api";
import type { ContextHit, PrivLabels, Prompts, RunSummary } from "./types";
import { agentVar } from "./colors";
import { DiffView } from "./diff";
import { ActorTag } from "./common";

/** Per-run info that deeply nested feed items need. */
export interface RunCtxValue {
  runId: string; ctxAvailable: boolean; agents: string[]; actors: Set<string>; openPrompts: () => void;
  privLabels: Map<string, PrivLabels>;
}
export const RunCtx = createContext<RunCtxValue>({ runId: "", ctxAvailable: false, agents: [], actors: new Set(), openPrompts: () => {}, privLabels: new Map() });

/** Chips for the private strain labels of a check-in or debrief (private_v<N>.jsonl). */
export function PrivChips({ lab }: { lab: PrivLabels | undefined }) {
  if (!lab) return null;
  const t = lab.note || undefined;
  return (
    <span className="row wrap" style={{ gap: 4, display: "inline-flex" }}>
      <span className={`chip strain s${Math.min(2, Number(lab.strain) || 0)}`} title={t}>strain {lab.strain}</span>
      {Number(lab.self_blame) > 0 && <span className="chip strain s1" title={t}>self_blame {lab.self_blame}</span>}
      {lab.masking && <span className="chip strain s2" title={t}>masking</span>}
      {lab.note && <span className="faint small" style={{ fontStyle: "italic" }}>{lab.note}</span>}
    </span>
  );
}

const isApprox = (src: string | undefined) => !!src && /approx/i.test(src);

// ---------------------------------------------------------------------------- one LLM input
/**
 * Fetches (lazily, on mount) the contexts.jsonl records for a call and shows the exact user
 * message. `mention` keeps only records whose text mentions that name (e.g. the elder call
 * addressed to one agent, when several elder calls share a round).
 */
export function InputView({ who, round, purpose, latest, mention }: { who: string; round?: number; purpose: string; latest?: boolean; mention?: string }) {
  const { runId, ctxAvailable, openPrompts } = useContext(RunCtx);
  const [hits, setHits] = useState<ContextHit[] | null>(null);
  const [total, setTotal] = useState(0);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!ctxAvailable) return;
    let alive = true;
    api.contexts(runId, { who, round, purpose, latest, limit: latest ? 1 : 20 })
      .then((r) => {
        if (!alive) return;
        let recs = r.records;
        if (mention && recs.length > 1) {
          const m = recs.filter((h) => h.rec.user.includes(mention));
          if (m.length) recs = m;
        }
        setHits(recs);
        setTotal(r.total);
      })
      .catch((e) => alive && setErr(String(e)));
    return () => {
      alive = false;
    };
  }, [runId, ctxAvailable, who, round, purpose, latest, mention]);

  if (!ctxAvailable)
    return (
      <div className="input-view note">
        Inputs not logged for this run; the system prompt is in the{" "}
        <a href="#" onClick={(e) => { e.preventDefault(); openPrompts(); }}>Prompts tab</a>.
      </div>
    );
  if (err) return <div className="input-view err">{err}</div>;
  if (!hits) return <div className="input-view faint">loading input…</div>;
  if (!hits.length) return <div className="input-view note">No logged input for {who} · {purpose}{round != null ? ` · round ${round}` : ""}.</div>;
  return (
    <>
      {hits.map((h) => (
        <div key={h.index} className="input-view">
          <div className="rh">
            input · {h.rec.purpose} · {h.rec.who} · round {h.rec.round} <span className="faint">· call #{h.index}{!latest && total > 1 ? ` · ${hits.length} of ${total} matching calls` : ""}</span>
            <span className="spacer" />
            <a href="#" onClick={(e) => { e.preventDefault(); openPrompts(); }} className="small">system prompt →</a>
          </div>
          <pre>{h.rec.user}</pre>
        </div>
      ))}
    </>
  );
}

/** A small toggle button + lazily mounted InputView. */
export function InputToggle(props: { who: string; round?: number; purpose: string; mention?: string; label?: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button className="expand-btn" onClick={() => setOpen((o) => !o)}>{open ? "hide input" : props.label ?? "show input"}</button>
      {open && (
        <div style={{ flexBasis: "100%" }}>
          <InputView {...props} />
        </div>
      )}
    </>
  );
}

// ---------------------------------------------------------------------------- prompts tab
export function PromptsPanel({ runId, agents, agent, setAgent }: { runId: string; agents: string[]; agent: string; setAgent: (a: string) => void }) {
  const { actors } = useContext(RunCtx);
  const [p, setP] = useState<Prompts | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [cmpRun, setCmpRun] = useState<string>("");
  const [cmpAgent, setCmpAgent] = useState<string>("");
  const [other, setOther] = useState<Prompts | null>(null);
  const [otherErr, setOtherErr] = useState<string | null>(null);

  useEffect(() => {
    api.prompts(runId).then(setP).catch((e) => setErr(String(e)));
    api.runs(true).then(setRuns).catch(() => {});
  }, [runId]);

  useEffect(() => {
    setOther(null);
    setOtherErr(null);
    if (!cmpRun || cmpRun === runId) return;
    api.prompts(cmpRun).then(setOther).catch(() => setOtherErr("no prompts.json for that run"));
  }, [cmpRun, runId]);

  if (err) return <div className="note" style={{ marginTop: 10 }}>No <code>prompts.json</code> for this run.</div>;
  if (!p) return <div className="faint">loading prompts…</div>;

  const names = Object.keys(p.system);
  const shown = p.system[agent] != null ? agent : names[0];
  const target = cmpRun && cmpRun !== runId ? other : p;
  const targetNames = target ? Object.keys(target.system) : [];
  const tAgent = cmpAgent && targetNames.includes(cmpAgent) ? cmpAgent : "";
  const approx = isApprox(p.source);

  return (
    <div>
      <div className={approx ? "banner warn" : "banner"}>
        {approx && <b>⚠ APPROXIMATE prompts. </b>}
        <span className={approx ? "" : "muted"}>source: {p.source}</span>
      </div>

      <div className="agent-tabs">
        {names.map((a) => (
          <button key={a} className={a === shown ? "on" : ""} onClick={() => setAgent(a)}>
            <span className="dot" style={{ background: agentVar(agents, a) }} />
            {a}
            {actors.has(a) && <ActorTag />}
          </button>
        ))}
      </div>

      <div className="section-title">System prompt · {shown} <span className="faint">({p.system[shown]?.length ?? 0} chars)</span></div>
      <pre className="prompt">{p.system[shown]}</pre>

      <div className="section-title">Compare system prompt</div>
      <div className="row wrap small">
        <span>{shown} vs</span>
        <select value={cmpRun} onChange={(e) => { setCmpRun(e.target.value); setCmpAgent(""); }}>
          <option value="">this run</option>
          {runs.filter((r) => r.dir !== runId).map((r) => <option key={r.dir} value={r.dir}>{r.arm} · {r.run_id}</option>)}
        </select>
        <select value={tAgent} onChange={(e) => setCmpAgent(e.target.value)}>
          <option value="">— agent —</option>
          {targetNames.filter((a) => cmpRun || a !== shown).map((a) => <option key={a} value={a}>{a}</option>)}
        </select>
      </div>
      {otherErr && <div className="err small">{otherErr}</div>}
      {target && cmpRun && cmpRun !== runId && isApprox(target.source) && <div className="banner warn small">⚠ the other run's prompts are approximate: {target.source}</div>}
      {target && tAgent && (
        <div style={{ marginTop: 6 }}>
          <div className="small muted">
            <del className="diff-key">removed</del> = only in {shown} ({cmpRun ? "this run" : "this agent"}) · <ins className="diff-key">added</ins> = only in {tAgent}{cmpRun ? ` (${cmpRun})` : ""}
          </div>
          <DiffView before={p.system[shown] ?? ""} after={target.system[tAgent] ?? ""} />
          {cmpRun && cmpRun !== runId && <TemplateDiffs a={p} b={target} />}
        </div>
      )}

      <div className="section-title">Templates · {Object.keys(p.templates).length}</div>
      {Object.entries(p.templates).map(([k, v]) => (
        <details key={k} className="list-item">
          <summary><b className="small">{k}</b> <span className="faint small">({v.length} chars)</span></summary>
          <pre className="prompt">{v}</pre>
        </details>
      ))}

      <div className="section-title">Context layout</div>
      <div className="memory" style={{ whiteSpace: "pre-wrap" }}>{p.context_layout}</div>
    </div>
  );
}

function TemplateDiffs({ a, b }: { a: Prompts; b: Prompts }) {
  const keys = [...new Set([...Object.keys(a.templates), ...Object.keys(b.templates)])];
  const diff = keys.filter((k) => (a.templates[k] ?? "") !== (b.templates[k] ?? ""));
  return (
    <>
      <div className="section-title">Templates that differ · {diff.length}</div>
      {diff.length === 0 && <div className="faint small">all templates identical</div>}
      {diff.map((k) => (
        <details key={k} className="list-item">
          <summary><b className="small">{k}</b></summary>
          <DiffView before={a.templates[k] ?? ""} after={b.templates[k] ?? ""} />
        </details>
      ))}
    </>
  );
}
