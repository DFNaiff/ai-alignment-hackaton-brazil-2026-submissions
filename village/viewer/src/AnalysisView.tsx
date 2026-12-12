/** Generic, compact rendering of runs/<id>/analysis.json (from `python -m village.analyze`):
 *  scalars as a key/value table, dicts of scalars as one-row tables, dicts of dicts as row tables. */
type J = unknown;
const isObj = (x: J): x is Record<string, J> => !!x && typeof x === "object" && !Array.isArray(x);
const isScalar = (x: J) => x == null || ["string", "number", "boolean"].includes(typeof x);

function fmt(v: J): string {
  if (v == null) return "–";
  if (typeof v === "number") return Number.isInteger(v) ? v.toLocaleString("en-US") : Math.abs(v) < 10 ? v.toFixed(3) : v.toFixed(1);
  if (typeof v === "boolean") return v ? "yes" : "no";
  if (Array.isArray(v)) return v.map(fmt).join(", ");
  if (isObj(v)) return JSON.stringify(v);
  return String(v);
}

function RowTable({ rows }: { rows: Record<string, Record<string, J>> }) {
  const cols: string[] = [];
  for (const r of Object.values(rows)) for (const k of Object.keys(r)) if (!cols.includes(k)) cols.push(k);
  return (
    <div style={{ overflowX: "auto" }}>
      <table className="tbl summary-tbl">
        <thead>
          <tr><th />{cols.map((c) => <th key={c} className="r">{c}</th>)}</tr>
        </thead>
        <tbody>
          {Object.entries(rows).map(([k, r]) => (
            <tr key={k}>
              <td style={{ whiteSpace: "nowrap" }}><b>{k}</b></td>
              {cols.map((c) => <td key={c} className="r num">{isScalar(r[c]) || Array.isArray(r[c]) ? fmt(r[c]) : <code className="small">{fmt(r[c])}</code>}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Block({ name, v }: { name: string; v: J }) {
  if (isObj(v) && Object.values(v).length && Object.values(v).every(isObj))
    return (
      <>
        <div className="section-title">{name}</div>
        <RowTable rows={v as Record<string, Record<string, J>>} />
      </>
    );
  if (isObj(v) && Object.values(v).every((x) => isScalar(x) || Array.isArray(x)))
    return (
      <>
        <div className="section-title">{name}</div>
        {Object.keys(v).length <= 4 ? (
          <RowTable rows={{ [name.split(" · ").pop()!]: v }} />
        ) : (
          <table className="tbl summary-tbl">
            <tbody>
              {Object.entries(v).map(([k, x]) => <tr key={k}><td className="muted">{k}</td><td className="num">{fmt(x)}</td></tr>)}
            </tbody>
          </table>
        )}
      </>
    );
  if (isObj(v)) {
    const flat = Object.fromEntries(Object.entries(v).filter(([, x]) => isScalar(x) || Array.isArray(x)));
    const nested = Object.entries(v).filter(([, x]) => isObj(x));
    return (
      <>
        <div className="section-title">{name}</div>
        <div style={{ paddingLeft: 8, borderLeft: "2px solid var(--grid)" }}>
          {Object.keys(flat).length > 0 && (
            <table className="tbl summary-tbl">
              <tbody>
                {Object.entries(flat).map(([k, x]) => <tr key={k}><td className="muted">{k}</td><td className="num">{fmt(x)}</td></tr>)}
              </tbody>
            </table>
          )}
          {nested.map(([k, x]) => <Block key={k} name={`${name} · ${k}`} v={x} />)}
        </div>
      </>
    );
  }
  return null;
}

export default function AnalysisView({ a }: { a: Record<string, J> }) {
  const scalars = Object.entries(a).filter(([, v]) => isScalar(v) || Array.isArray(v));
  const blocks = Object.entries(a).filter(([, v]) => isObj(v));
  return (
    <div>
      <div className="small muted" style={{ margin: "8px 0" }}>From <code>analysis.json</code> (written by <code>python -m village.analyze</code>). Press ↻ in the header to reload.</div>
      <table className="tbl summary-tbl">
        <tbody>
          {scalars.map(([k, v]) => (
            <tr key={k}><td className="muted">{k}</td><td>{fmt(v)}</td></tr>
          ))}
        </tbody>
      </table>
      {blocks.map(([k, v]) => <Block key={k} name={k} v={v} />)}
    </div>
  );
}
