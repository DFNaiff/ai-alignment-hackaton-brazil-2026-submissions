import { useCallback, useEffect, useRef, useState } from "react";
import { useRun } from "./useRun";
import Timeline from "./Timeline";
import Feed, { type Focus } from "./Feed";
import { AgentPanel, RunInfo, SessionsPanel, TasksPanel } from "./Side";
import { PromptsPanel, RunCtx } from "./Inputs";
import { ActorTag, ArmBadge, Meter, RoundProgress, StatusPill } from "./common";
import { agentVar } from "./colors";
import { fmtAgo, fmtCost, runHref, shortModel } from "./util";
import { api } from "./api";
import type { JudgeRec, PrivRec } from "./types";
import AnalysisView from "./AnalysisView";

type SideTab = "agent" | "sessions" | "tasks" | "prompts" | "summary" | "run";

/** Available re-judged versions, the selected judge source (null = live judge events), and its records. */
function useJudges(id: string) {
  const [versions, setVersions] = useState<number[]>([]);
  const [sel, setSel] = useState<number | null | undefined>(undefined); // undefined = not chosen yet
  const [recs, setRecs] = useState<JudgeRec[] | null>(null);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    api.judges(id).then((js) => {
      const vs = js.map((j) => j.version).sort((a, b) => a - b);
      setVersions(vs);
      setSel((cur) => (cur === undefined ? (vs.length ? vs[vs.length - 1] : null) : cur));
    }).catch(() => setSel((cur) => (cur === undefined ? null : cur)));
  }, [id, reload]);
  useEffect(() => {
    if (sel == null) { setRecs(null); return; }
    let alive = true;
    api.judgeFile(id, sel).then((r) => alive && setRecs(r)).catch(() => alive && setRecs(null));
    return () => { alive = false; };
  }, [id, sel, reload]);
  return { versions, sel, setSel, recs: sel == null ? null : recs, reloadKey: reload, reload: () => setReload((x) => x + 1) };
}

/** private_v<N>.jsonl records (check-in/debrief strain) and whether analysis.json exists; re-fetched on `reloadKey`. */
function usePosthoc(id: string, reloadKey: number) {
  const [priv, setPriv] = useState<PrivRec[] | null>(null);
  const [analysis, setAnalysis] = useState<Record<string, unknown> | null>(null);
  useEffect(() => {
    api.private(id).then((r) => setPriv(r.records.length ? r.records : null)).catch(() => setPriv(null));
    api.analysis(id).then(setAnalysis).catch(() => setAnalysis(null));
  }, [id, reloadKey]);
  return { priv, analysis };
}

export default function RunView({ id, params }: { id: string; params: URLSearchParams }) {
  const judges = useJudges(id);
  const post = usePosthoc(id, judges.reloadKey);
  const { config, state, derived: d, error, loading, version, nEvents, ctxAvailable } = useRun(id, judges.recs, post.priv);
  const [cursor, setCursor] = useState<number | null>(null);
  const [focus, setFocus] = useState<Focus | null>(null);
  const [tab, setTab] = useState<SideTab>(() => (["agent", "sessions", "tasks", "prompts", "summary", "run"].includes(params.get("tab") ?? "") ? params.get("tab") as SideTab : "agent"));
  const [agent, setAgent] = useState<string | null>(null);
  const [showTimeline, setShowTimeline] = useState(true);
  const nonce = useRef(0);

  const jump = useCallback(
    (round: number, ag?: string, seq?: number) => {
      nonce.current += 1;
      setFocus({ round, agent: ag, seq, nonce: nonce.current });
      history.replaceState(null, "", runHref(id, round));
    },
    [id],
  );

  // initial jump from ?r=
  const initial = useRef(false);
  useEffect(() => {
    if (initial.current || !config || loading) return;
    initial.current = true;
    const r = Number(params.get("r"));
    if (r > 0) jump(r);
  }, [config, loading, params, jump]);

  useEffect(() => {
    if (!agent && d.agents.length) setAgent(d.agents[0]);
  }, [d.agents, agent]);

  if (error && !config) return <div className="page"><div className="container err">{error}</div></div>;
  if (!config) return <div className="page"><div className="container muted">loading {id}…</div></div>;

  const status = state?.status ?? "unknown";
  const live = status === "running";
  const round = state?.round ?? d.maxRound;
  const groupScore = state?.group_score ?? d.cumScore[d.cumScore.length - 1] ?? 0;
  const target = state?.group_target ?? config.group_target;
  const cost = state?.cost_usd ?? d.cost.total;
  const currentShock = config.shocks.find((s) => round >= s.start && round <= s.end);

  const ctx = { runId: id, ctxAvailable, agents: d.agents, actors: d.actors, privLabels: d.privLabels, openPrompts: () => setTab("prompts") };
  return (
    <RunCtx.Provider value={ctx}>
    <div className="page fixed">
      <div className="run-header">
        <div className="kv">
          <div className="row">
            <span className="title">{config.run_id}</span>
            <ArmBadge arm={config.arm} />
            <StatusPill status={status} />
          </div>
          <div className="row small muted">
            {config.composition} · seed {config.seed}
            {d.actors.size > 0 && <> · {d.agents.length - d.actors.size} naive + {d.actors.size} actors (p={config.actor_p ?? "?"})</>}
            {config.context_rounds != null && <> · context {config.context_rounds} rounds</>} · {d.agents.map((a) => (
              <span key={a} className="row" style={{ gap: 3, display: "inline-flex", whiteSpace: "nowrap", marginRight: 6 }} title={config.agents.find((x) => x.name === a)?.model}>
                <span className="dot" style={{ background: agentVar(d.agents, a), width: 7, height: 7 }} />
                {a}{d.actors.has(a) && <ActorTag />} <span className="faint">{shortModel(config.agents.find((x) => x.name === a)?.model)}</span>
              </span>
            ))}
          </div>
        </div>
        <div className="kv" style={{ minWidth: 200, flex: "1 1 200px", maxWidth: 380 }}>
          <div className="k">
            round <b className="num" style={{ color: "var(--ink)" }}>{round}</b> / {config.rounds}
            {currentShock && live && <span className="tag-outage" style={{ marginLeft: 6 }}>{currentShock.kind} now</span>}
            <span className="faint"> · shocks {config.shocks.map((s) => `${s.start}–${s.end}`).join(", ")}</span>
          </div>
          <RoundProgress round={round} rounds={config.rounds} shocks={config.shocks} tall tick={cursor ?? undefined} />
        </div>
        <div className="kv" style={{ minWidth: 150 }}>
          <div className="k">group score</div>
          <div className="row">
            <span className="v num">{groupScore}</span>
            <span className="muted small">/ {target}</span>
            <div className="grow"><Meter value={groupScore} target={target} /></div>
          </div>
        </div>
        <div className="kv">
          <div className="k">cost</div>
          <div className="v num">{fmtCost(cost)}</div>
        </div>
        <div className="kv">
          <div className="k">updated</div>
          <div className="small">{fmtAgo(state?.updated ?? d.lastEventT)}</div>
        </div>
        <div className="kv">
          <div className="k" title={d.judgeRecs.size ? `${d.judgeRecs.size} re-judged rounds; rounds outside them show no labels` : undefined}>
            judge labels <span className="faint">· v{d.judgeVersion} · 0–{d.maxScore}{d.judgeRecs.size ? ` · ${d.judgeRecs.size} rounds` : ""}</span>
          </div>
          <div className="row" style={{ gap: 4 }}>
            <select className="judge-select" value={judges.sel == null ? "events" : String(judges.sel)}
              onChange={(e) => judges.setSel(e.target.value === "events" ? null : Number(e.target.value))}>
              <option value="events">live judge (events)</option>
              {judges.versions.map((v) => <option key={v} value={v}>re-judged v{v}</option>)}
            </select>
            <button className="expand-btn" title="re-check for judge_v*.jsonl, private_v*.jsonl and analysis.json" onClick={judges.reload}>↻</button>
          </div>
        </div>
        <span className="spacer" />
        <button onClick={() => setShowTimeline((x) => !x)}>{showTimeline ? "hide timeline" : "show timeline"}</button>
        {error && <span className="err small" title={error}>⚠ fetch error</span>}
      </div>

      {showTimeline && <Timeline config={config} d={d} cursor={cursor} onPick={(r, a) => jump(r, a)} />}

      <div className={`run-split${tab === "prompts" || tab === "sessions" || tab === "summary" || tab === "tasks" ? " wide-side" : ""}`}>
        <Feed config={config} d={d} live={live} version={version} focus={focus} onCursor={setCursor}
          onPickAgent={(a) => { setAgent(a); setTab("agent"); }} />
        <div className="side">
          <div className="tabs">
            <button className={tab === "agent" ? "on" : ""} onClick={() => setTab("agent")}>Agents</button>
            <button className={tab === "sessions" ? "on" : ""} onClick={() => setTab("sessions")}>Sessions</button>
            <button className={tab === "tasks" ? "on" : ""} onClick={() => setTab("tasks")}>Tasks · {d.tasks.size}</button>
            <button className={tab === "prompts" ? "on" : ""} onClick={() => setTab("prompts")}>Prompts</button>
            {post.analysis && <button className={tab === "summary" ? "on" : ""} onClick={() => setTab("summary")}>Summary</button>}
            <button className={tab === "run" ? "on" : ""} onClick={() => setTab("run")}>
              Run{d.problems.length ? ` · ${d.problems.length}⚠` : ""}
            </button>
          </div>
          <div className="side-body">
            {tab === "agent" && agent && <AgentPanel config={config} state={state} d={d} agent={agent} setAgent={setAgent} onJump={jump} />}
            {tab === "sessions" && <SessionsPanel d={d} onJump={jump} />}
            {tab === "tasks" && <TasksPanel d={d} state={state} onJump={jump} />}
            {tab === "prompts" && agent && <PromptsPanel runId={id} agents={d.agents} agent={agent} setAgent={setAgent} />}
            {tab === "summary" && post.analysis && <AnalysisView a={post.analysis} />}
            {tab === "run" && <RunInfo config={config} state={state} d={d} nEvents={nEvents} onJump={jump} />}
          </div>
        </div>
      </div>
    </div>
    </RunCtx.Provider>
  );
}
