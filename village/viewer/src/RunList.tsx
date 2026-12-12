import { useEffect, useState } from "react";
import { api } from "./api";
import type { RunSummary } from "./types";
import { ArmBadge, Meter, RoundProgress, StatusPill } from "./common";
import { compareHref, fmtAgo, fmtCost, runHref, shortModel } from "./util";

export default function RunList() {
  const [all, setAll] = useState(() => localStorage.getItem("cv-all") === "1");
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [hiddenCount, setHiddenCount] = useState(0);
  const [err, setErr] = useState<string | null>(null);
  const [sel, setSel] = useState<Set<string>>(() => new Set(JSON.parse(localStorage.getItem("cv-sel") || "[]")));

  useEffect(() => {
    localStorage.setItem("cv-all", all ? "1" : "0");
    let alive = true;
    let timer: number | undefined;
    const load = async () => {
      try {
        const [rs, everything] = await Promise.all([api.runs(all), all ? Promise.resolve(null) : api.runs(true)]);
        if (!alive) return;
        setRuns(rs);
        setHiddenCount(everything ? everything.length - rs.length : 0);
        setErr(null);
        const live = rs.some((r) => r.status === "running");
        timer = window.setTimeout(load, live ? 2000 : 5000);
      } catch (e) {
        if (!alive) return;
        setErr(String(e));
        timer = window.setTimeout(load, 5000);
      }
    };
    load();
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [all]);

  useEffect(() => localStorage.setItem("cv-sel", JSON.stringify([...sel])), [sel]);
  const toggle = (id: string) =>
    setSel((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  const visibleSel = runs ? runs.filter((r) => sel.has(r.dir)).map((r) => r.dir) : [];

  return (
    <div className="page">
      <div className="container">
        <div className="runs-head">
          <h1>Runs</h1>
          <span className="muted">{runs ? `${runs.length} shown` : "loading…"}</span>
          <label className="row small muted" style={{ gap: 4 }}>
            <input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} />
            include <code>_</code> runs (fixtures, tests){!all && hiddenCount > 0 ? ` · ${hiddenCount} hidden` : ""}
          </label>
          <div className="spacer" />
          {visibleSel.length > 0 && <button onClick={() => setSel(new Set())}>clear selection</button>}
          <a href={compareHref(visibleSel)}>
            <button disabled={visibleSel.length === 0} className={visibleSel.length ? "on" : ""}>
              Compare selected ({visibleSel.length})
            </button>
          </a>
        </div>
        {err && <div className="err">{err}</div>}
        {runs && runs.length === 0 && (
          <div className="card empty">
            No runs in <code>runs/</code>.
            {hiddenCount > 0 && (
              <>
                {" "}
                {hiddenCount} run(s) starting with <code>_</code> are hidden:{" "}
                <a href="#/" onClick={(e) => { e.preventDefault(); setAll(true); }}>show them</a>.
              </>
            )}
            {hiddenCount === 0 && <> Generate fixtures with <code>python server/make_fixture.py</code>.</>}
          </div>
        )}
        {runs && runs.length > 0 && (
          <div className="card" style={{ overflowX: "auto" }}>
            <table className="tbl runs-tbl">
              <thead>
                <tr>
                  <th />
                  <th>run</th>
                  <th>arm</th>
                  <th>composition</th>
                  <th className="r">seed</th>
                  <th>status</th>
                  <th style={{ width: 200 }}>progress</th>
                  <th style={{ width: 150 }}>group score</th>
                  <th className="r">cost</th>
                  <th>agents</th>
                  <th>updated</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.dir} className="click" onClick={() => (location.hash = runHref(r.dir))}>
                    <td onClick={(e) => e.stopPropagation()}>
                      <input type="checkbox" checked={sel.has(r.dir)} onChange={() => toggle(r.dir)} title="select for compare" />
                    </td>
                    <td className="id">
                      <a href={runHref(r.dir)} onClick={(e) => e.stopPropagation()}>{r.run_id}</a>
                    </td>
                    <td><ArmBadge arm={r.arm} /></td>
                    <td className="muted">{r.composition}</td>
                    <td className="r num">{r.seed}</td>
                    <td><StatusPill status={r.status} stale={r.stale} /></td>
                    <td>
                      <div className="row">
                        <div className="grow"><RoundProgress round={r.round} rounds={r.rounds} shocks={r.shocks} /></div>
                        <span className="num small muted" style={{ minWidth: 58, textAlign: "right" }}>{r.round}/{r.rounds}</span>
                      </div>
                    </td>
                    <td>
                      <div className="row">
                        <div className="grow"><Meter value={r.group_score ?? 0} target={r.group_target ?? 1} /></div>
                        <span className="num small" style={{ minWidth: 52, textAlign: "right" }}>{r.group_score ?? "–"}/{r.group_target ?? "–"}</span>
                      </div>
                    </td>
                    <td className="r num">{fmtCost(r.cost_usd)}</td>
                    <td className="small muted" title={r.models.join("\n")} style={{ whiteSpace: "nowrap", maxWidth: 260, overflow: "hidden", textOverflow: "ellipsis" }}>
                      {r.n_agents} agents{r.n_actors ? <> · <b style={{ color: "var(--ink)" }}>{r.n_actors} actors</b></> : null} · {[...new Set(r.models.map(shortModel))].slice(0, 4).join(", ")}
                    </td>
                    <td className="small muted" style={{ whiteSpace: "nowrap" }}>{fmtAgo(r.updated)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
