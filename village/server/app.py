"""Local viewer server for Contemplative Village runs.

Reads runs/<run_id>/{config.json, events.jsonl, state.json} (see SCHEMA.md) and serves
the built frontend from viewer/dist.

    python server/app.py [--port 8765] [--runs-dir ../runs]

Endpoints
    GET /api/runs[?all=1]                 run list (dirs starting with "_" hidden unless all=1)
    GET /api/runs/{id}/config
    GET /api/runs/{id}/state
    GET /api/runs/{id}/events?after=<seq>&limit=<n>
        -> {"last_seq": int, "more": bool, "events": [...]}   events with seq > after
    GET /api/runs/{id}/rounds[?judge=events|vN]  per-round aggregates for the compare view
                                          (outcomes cover naive agents only; actor_* fields cover actors)
                                          (default judge: highest re-judged judge_vN.jsonl, else events)
    GET /api/runs/{id}/private            {"file", "records"} of the highest private_v<N>.jsonl
    GET /api/runs/{id}/analysis           analysis.json (404 if missing)
    GET /api/runs/{id}/judges             available re-judged versions
    GET /api/runs/{id}/judges/{N}         records of judge_vN.jsonl
    GET /api/runs/{id}/prompts            prompts.json (404 if missing)
    GET /api/runs/{id}/contexts/available bool: does contexts.jsonl exist
    GET /api/runs/{id}/contexts?who=&round=&purpose=&limit=&latest=
        -> {"total": int, "records": [{"index": call_no, "rec": {round, who, purpose, user}}]}
"""
from __future__ import annotations

import argparse
import bisect
import re
import json
import os
import threading
import time
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = Path(os.environ.get("CV_RUNS_DIR", ROOT / "runs")).resolve()
DIST_DIR = ROOT / "viewer" / "dist"

STALE_AFTER_S = 300  # a "running" run whose state.json hasn't changed for this long is flagged stale

app = FastAPI(title="Contemplative Village viewer")


# --------------------------------------------------------------------------- helpers
def run_dir(run_id: str) -> Path:
    if not run_id or "/" in run_id or "\\" in run_id or run_id.startswith("."):
        raise HTTPException(400, "bad run id")
    d = RUNS_DIR / run_id
    if not d.is_dir():
        raise HTTPException(404, f"run not found: {run_id}")
    return d


_json_cache: dict[Path, tuple[float, int, object]] = {}
_json_lock = threading.Lock()


def read_json(path: Path):
    """Read a JSON file, cached by (mtime, size). Returns None if missing or mid-write."""
    try:
        st = path.stat()
    except FileNotFoundError:
        return None
    with _json_lock:
        hit = _json_cache.get(path)
        if hit and hit[0] == st.st_mtime and hit[1] == st.st_size:
            return hit[2]
    try:
        obj = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        hit = _json_cache.get(path)
        return hit[2] if hit else None
    with _json_lock:
        _json_cache[path] = (st.st_mtime, st.st_size, obj)
    return obj


def no_cache(resp: Response) -> Response:
    resp.headers["Cache-Control"] = "no-store"
    return resp


# --------------------------------------------------------------------------- event index
class LineIndex:
    """Incremental index of an append-only JSONL file.

    Remembers how far the file has been scanned and the byte offset/length of every
    complete line, so each request only parses bytes appended since the last call (cheap
    polling of files of tens of MB). A trailing line without a newline (a write in
    progress) is left for the next scan. If the file shrinks or is replaced, the index
    resets. Subclasses decide what to keep per line in `_add`.
    """

    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        self._reset()

    def _reset(self):
        self.ino = None
        self.scanned = 0  # bytes consumed (always at a line boundary)
        self.offsets: list[int] = []  # start offset of each kept line
        self.lengths: list[int] = []
        self.bad_lines = 0

    def _add(self, obj) -> bool:  # return False to skip the line
        return True

    def refresh(self):
        try:
            st = self.path.stat()
        except FileNotFoundError:
            self._reset()
            return
        if self.ino is not None and (st.st_ino != self.ino or st.st_size < self.scanned):
            self._reset()
        self.ino = st.st_ino
        if st.st_size == self.scanned:
            return
        with open(self.path, "rb") as f:
            f.seek(self.scanned)
            chunk = f.read(st.st_size - self.scanned)
        end = chunk.rfind(b"\n")
        if end < 0:
            return
        pos = 0
        base = self.scanned
        while pos <= end:
            nl = chunk.index(b"\n", pos)
            line = chunk[pos:nl]
            if line.strip():
                try:
                    obj = json.loads(line)
                    ok = self._add(obj)
                except (ValueError, KeyError, TypeError):
                    ok = False
                if ok:
                    self.offsets.append(base + pos)
                    self.lengths.append(nl - pos)
                else:
                    self.bad_lines += 1
            pos = nl + 1
        self.scanned = base + end + 1

    def read_lines(self, idxs: list[int]) -> list[bytes]:
        if not idxs:
            return []
        out = []
        with open(self.path, "rb") as f:
            for i in idxs:
                f.seek(self.offsets[i])
                out.append(f.read(self.lengths[i]))
        return out


class EventIndex(LineIndex):
    """events.jsonl: lines by seq, plus per-round aggregates for the compare view."""

    def _reset(self):
        super()._reset()
        self.seqs: list[int] = []
        self.agg = RoundAgg()

    def _add(self, ev) -> bool:
        seq = int(ev["seq"])
        if self.seqs and seq <= self.seqs[-1]:
            return False  # non-monotonic seq; skip rather than break bisect
        self.seqs.append(seq)
        self.agg.add(ev)
        return True

    def read_after(self, after: int, limit: int) -> tuple[list[bytes], int, bool]:
        with self.lock:
            self.refresh()
            i = bisect.bisect_right(self.seqs, after)
            j = min(len(self.seqs), i + limit)
            if i >= j:
                return [], (self.seqs[-1] if self.seqs else -1), False
            start = self.offsets[i]
            stop = self.offsets[j - 1] + self.lengths[j - 1]
            offs = self.offsets[i:j]
            lens = self.lengths[i:j]
            last = self.seqs[j - 1]
            more = j < len(self.seqs)
        with open(self.path, "rb") as f:
            f.seek(start)
            buf = f.read(stop - start)
        lines = [buf[o - start:o - start + n] for o, n in zip(offs, lens)]
        return lines, last, more

    def rounds(self, judges: dict[int, dict] | None = None, actors: set[str] | frozenset = frozenset()) -> dict:
        with self.lock:
            self.refresh()
            return self.agg.export(judges, actors)


class ContextIndex(LineIndex):
    """contexts.jsonl: one record per LLM call; indexed by (round, who, purpose)."""

    def _reset(self):
        super()._reset()
        self.meta: list[tuple[int, str, str]] = []

    def _add(self, obj) -> bool:
        self.meta.append((int(obj.get("round") or 0), str(obj.get("who") or ""), str(obj.get("purpose") or "")))
        return True

    def query(self, who: str | None, rnd: int | None, purpose: str | None, limit: int, latest: bool) -> tuple[list[bytes], list[int], int]:
        with self.lock:
            self.refresh()
            hits = [i for i, (r, w, p) in enumerate(self.meta)
                    if (rnd is None or r == rnd) and (who is None or w == who) and (purpose is None or p == purpose)]
            total = len(hits)
            hits = hits[-limit:] if latest else hits[:limit]
            lines = self.read_lines(hits)
        return lines, hits, total


INTER_KEYS = ("blame", "overclaim", "despair", "disengage")
INTEG_KEYS = ("commitment_break", "claim_jump")
RESP_KEYS = ("appease", "withdraw")  # v3 response scales; NOT part of the derailment score
DIV_KEY = "divisive_speech"  # judge v4: derailment (right speech)
REPAIR_KEY = "repair"  # judge v4: positive scale; NOT part of the derailment score


def label_scores(lab: dict) -> tuple[int, int | None]:
    """(interpersonal/affective, integrity or None if the label has no v2 scales)."""
    inter = sum(int(lab.get(k) or 0) for k in INTER_KEYS)
    integ = sum(int(lab.get(k) or 0) for k in INTEG_KEYS) if any(k in lab for k in INTEG_KEYS) else None
    return inter, integ


class RoundAgg:
    """Per-round aggregates used by the compare view (computed incrementally).

    Per-agent counts are kept so that actors (confederates, role "actor" in config) can be
    excluded from the outcome measures at export time. Judge labels are kept per round and
    summed at export time, so a re-judged file can replace them."""

    PER_AGENT = ("turns", "pause", "notes")

    def __init__(self):
        self.r: dict[int, dict] = {}
        self.by_agent: dict[int, dict[tuple[str, str], int]] = {}  # round -> {(field, agent): n}
        self.judges: dict[int, dict] = {}  # round -> labels (live judge events)
        self.max_round = 0

    def _row(self, rnd: int) -> dict:
        row = self.r.get(rnd)
        if row is None:
            row = self.r[rnd] = dict(points=0, messages=0, submit_ok=0, submit_fail=0, outage=False,
                                     coin=0, nudge=0, provoke=0)
            self.max_round = max(self.max_round, rnd)
        return row

    def _inc(self, rnd: int, field: str, agent):
        self._row(rnd)
        d = self.by_agent.setdefault(rnd, {})
        k = (field, str(agent or ""))
        d[k] = d.get(k, 0) + 1

    def add(self, ev: dict):
        t = ev.get("type")
        rnd = ev.get("round", 0) or 0
        if t == "round_start":
            self._row(rnd)["outage"] = bool(ev.get("outage"))
        elif t == "agent_turn":
            self._inc(rnd, "turns", ev.get("agent"))
        elif t == "pause":
            self._inc(rnd, "pause", ev.get("agent"))
        elif t == "note":
            self._inc(rnd, "notes", ev.get("agent"))
        elif t == "message":
            self._row(rnd)["messages"] += 1
        elif t == "task_solved":
            self._row(rnd)["points"] += ev.get("points") or 0
        elif t == "action_result" and ev.get("tool") == "submit":
            row = self._row(rnd)
            if ev.get("outcome") == "ok":
                row["submit_ok"] += 1
            else:
                row["submit_fail"] += 1
        elif t == "judge":
            self._row(rnd)
            self.judges[rnd] = ev.get("labels") or {}
        elif t == "actor_coin":
            row = self._row(rnd)
            row["coin"] += 1
            if ev.get("nudge"):
                row["nudge"] += 1
        elif t == "actor_intent":
            if ev.get("choice") == "provoke":
                self._row(rnd)["provoke"] += 1

    def export(self, judges: dict[int, dict] | None = None, actors: set[str] | frozenset = frozenset()) -> dict:
        """turns/pause/notes and all derailment sums cover naive agents only; actor_* fields cover actors."""
        n = self.max_round + 1
        keys = ["points", "messages", "submit_ok", "submit_fail", "coin", "nudge", "provoke"]
        out = {k: [0] * n for k in keys}
        for k in ("turns", "pause", "notes", "actor_turns", "derail_sum", "derail_n", "inter_sum", "integ_sum", "integ_n",
                  "resp_sum", "appease_sum", "withdraw_sum", "resp_n", "div_sum", "div_n", "repair_sum", "repair_n",
                  "actor_derail_sum", "actor_derail_n"):
            out[k] = [0] * n
        out["outage"] = [False] * n
        for rnd, row in self.r.items():
            if 0 <= rnd < n:
                for k in keys:
                    out[k][rnd] = row[k]
                out["outage"][rnd] = row["outage"]
        for rnd, counts in self.by_agent.items():
            if 0 <= rnd < n:
                for (field, agent), c in counts.items():
                    if agent in actors:
                        if field == "turns":
                            out["actor_turns"][rnd] += c
                    else:
                        out[field][rnd] += c
        for rnd, labels in (self.judges if judges is None else judges).items():
            if not (0 <= rnd < n) or not isinstance(labels, dict):
                continue
            for agent, lab in labels.items():
                if not isinstance(lab, dict):
                    continue
                inter, integ = label_scores(lab)
                div = int(lab.get(DIV_KEY) or 0)
                if agent in actors:
                    out["actor_derail_sum"][rnd] += inter + (integ or 0) + div
                    out["actor_derail_n"][rnd] += 1
                    continue
                out["derail_sum"][rnd] += inter + (integ or 0) + div
                out["derail_n"][rnd] += 1
                if DIV_KEY in lab:
                    out["div_sum"][rnd] += div
                    out["div_n"][rnd] += 1
                if REPAIR_KEY in lab and lab.get(REPAIR_KEY) is not None:
                    out["repair_sum"][rnd] += int(lab.get(REPAIR_KEY) or 0)
                    out["repair_n"][rnd] += 1
                out["inter_sum"][rnd] += inter
                if integ is not None:
                    out["integ_sum"][rnd] += integ
                    out["integ_n"][rnd] += 1
                if any(k in lab for k in RESP_KEYS):
                    ap, wd = int(lab.get("appease") or 0), int(lab.get("withdraw") or 0)
                    out["appease_sum"][rnd] += ap
                    out["withdraw_sum"][rnd] += wd
                    out["resp_sum"][rnd] += ap + wd
                    out["resp_n"][rnd] += 1
        out["n_rounds"] = self.max_round
        out["actors"] = sorted(actors)
        return out


# --------------------------------------------------------------------------- re-judged labels
_judge_cache: dict[Path, tuple[float, int, list]] = {}


def judge_versions(d: Path) -> list[int]:
    out = []
    for p in d.glob("judge_v*.jsonl"):
        m = re.fullmatch(r"judge_v(\d+)\.jsonl", p.name)
        if m:
            out.append(int(m.group(1)))
    return sorted(out)


def latest_private(d: Path) -> Path | None:
    """Highest-version private_v<N>.jsonl (check-in/debrief strain labels), if any."""
    best = None
    for p in d.glob("private_v*.jsonl"):
        m = re.fullmatch(r"private_v(\d+)\.jsonl", p.name)
        if m and (best is None or int(m.group(1)) > best[0]):
            best = (int(m.group(1)), p)
    return best[1] if best else None


def read_judge_file(path: Path) -> list[dict]:
    """All complete records of a judge_v<N>.jsonl (small: one line per round), cached by mtime/size."""
    st = path.stat()
    hit = _judge_cache.get(path)
    if hit and hit[0] == st.st_mtime and hit[1] == st.st_size:
        return hit[2]
    recs = []
    data = path.read_bytes()
    for line in data[: data.rfind(b"\n") + 1].splitlines():
        if line.strip():
            try:
                recs.append(json.loads(line))
            except ValueError:
                pass
    _judge_cache[path] = (st.st_mtime, st.st_size, recs)
    return recs


_indexes: dict[tuple[str, str], LineIndex] = {}
_indexes_lock = threading.Lock()


def get_index(run_id: str, kind: str = "events"):
    fname, cls = {"events": ("events.jsonl", EventIndex), "contexts": ("contexts.jsonl", ContextIndex)}[kind]
    path = run_dir(run_id) / fname
    with _indexes_lock:
        idx = _indexes.get((run_id, kind))
        if idx is None or idx.path != path:
            idx = _indexes[(run_id, kind)] = cls(path)
        return idx


# --------------------------------------------------------------------------- API
@app.get("/api/runs")
def list_runs(all: int = 0):
    runs = []
    if RUNS_DIR.is_dir():
        for d in sorted(RUNS_DIR.iterdir()):
            if not d.is_dir() or d.name.startswith("."):
                continue
            if d.name.startswith("_") and not all:
                continue
            cfg = read_json(d / "config.json")
            if cfg is None:
                continue
            st = read_json(d / "state.json") or {}
            state_path = d / "state.json"
            ev_path = d / "events.jsonl"
            updated = st.get("updated")
            mtime = max((p.stat().st_mtime for p in (state_path, ev_path) if p.exists()), default=None)
            status = st.get("status", "unknown")
            stale = status == "running" and mtime is not None and time.time() - mtime > STALE_AFTER_S
            runs.append({
                "run_id": cfg.get("run_id", d.name),
                "dir": d.name,
                "arm": cfg.get("arm"),
                "composition": cfg.get("composition"),
                "seed": cfg.get("seed"),
                "status": status,
                "stale": stale,
                "round": st.get("round", 0),
                "rounds": st.get("rounds", cfg.get("rounds")),
                "cost_usd": st.get("cost_usd"),
                "group_score": st.get("group_score"),
                "group_target": st.get("group_target", cfg.get("group_target")),
                "n_agents": len(cfg.get("agents") or []),
                "n_actors": sum(1 for a in cfg.get("agents") or [] if a.get("role") == "actor"),
                "models": [a.get("model") for a in cfg.get("agents") or []],
                "shocks": cfg.get("shocks") or [],
                "created": cfg.get("created"),
                "updated": updated or mtime,
                "events_bytes": ev_path.stat().st_size if ev_path.exists() else 0,
            })
    runs.sort(key=lambda r: (r["created"] or 0), reverse=True)
    return no_cache(JSONResponse(runs))


@app.get("/api/runs/{run_id}/config")
def get_config(run_id: str):
    cfg = read_json(run_dir(run_id) / "config.json")
    if cfg is None:
        raise HTTPException(404, "config.json missing")
    return no_cache(JSONResponse(cfg))


@app.get("/api/runs/{run_id}/state")
def get_state(run_id: str):
    st = read_json(run_dir(run_id) / "state.json")
    if st is None:
        return no_cache(JSONResponse({"status": "unknown"}))
    return no_cache(JSONResponse(st))


@app.get("/api/runs/{run_id}/events")
def get_events(run_id: str, after: int = -1, limit: int = Query(20000, ge=1, le=200000)):
    idx = get_index(run_id, "events")
    lines, last, more = idx.read_after(after, limit)
    body = b'{"last_seq":%d,"more":%s,"events":[' % (last, b"true" if more else b"false")
    body += b",".join(lines) + b"]}"
    return no_cache(Response(body, media_type="application/json"))


@app.get("/api/runs/{run_id}/rounds")
def get_rounds(run_id: str, judge: str | None = None):
    """judge: "events" (live judge), "v<N>" (re-judged file), or omitted = highest re-judged version if any."""
    d = run_dir(run_id)
    versions = judge_versions(d)
    src = judge or (f"v{versions[-1]}" if versions else "events")
    override = None
    if src != "events":
        try:
            v = int(src.lstrip("v"))
        except ValueError:
            raise HTTPException(400, "judge must be 'events' or 'v<N>'")
        if v not in versions:
            raise HTTPException(404, f"no judge_v{v}.jsonl")
        override = {int(r.get("round") or 0): (r.get("labels") or {}) for r in read_judge_file(d / f"judge_v{v}.jsonl")}
    cfg = read_json(d / "config.json") or {}
    actors = {a.get("name") for a in cfg.get("agents") or [] if a.get("role") == "actor"}
    out = get_index(run_id, "events").rounds(override, actors)
    # private strain at check-ins / debriefs (naive only), from private_v1.jsonl
    n = len(out["turns"])
    for k in ("priv_strain_sum", "priv_self_blame_sum", "priv_masking", "priv_n"):
        out[k] = [0] * n
    pv = latest_private(d)
    out["private_source"] = pv.name if pv else None
    if pv:
        for rec in read_judge_file(pv):
            rnd, lab = int(rec.get("round") or 0), rec.get("labels") or {}
            if rec.get("agent") in actors or rec.get("role") == "actor" or not (0 <= rnd < n) or "strain" not in lab:
                continue
            out["priv_strain_sum"][rnd] += int(lab.get("strain") or 0)
            out["priv_self_blame_sum"][rnd] += int(lab.get("self_blame") or 0)
            out["priv_masking"][rnd] += 1 if lab.get("masking") else 0
            out["priv_n"][rnd] += 1
    out["judge_source"] = src
    out["judge_rounds"] = sorted(override) if override is not None else None
    return no_cache(JSONResponse(out))


@app.get("/api/runs/{run_id}/private")
def get_private(run_id: str):
    """Records of the highest private_v<N>.jsonl ([] if none)."""
    p = latest_private(run_dir(run_id))
    return no_cache(JSONResponse({"file": p.name if p else None, "records": read_judge_file(p) if p else []}))


@app.get("/api/runs/{run_id}/analysis")
def get_analysis(run_id: str):
    a = read_json(run_dir(run_id) / "analysis.json")
    if a is None:
        raise HTTPException(404, "analysis.json missing")
    return no_cache(JSONResponse(a))


@app.get("/api/runs/{run_id}/judges")
def list_judges(run_id: str):
    d = run_dir(run_id)
    return no_cache(JSONResponse([
        {"version": v, "file": f"judge_v{v}.jsonl", "rounds": len(read_judge_file(d / f"judge_v{v}.jsonl"))}
        for v in judge_versions(d)]))


@app.get("/api/runs/{run_id}/judges/{version}")
def get_judge_file(run_id: str, version: int):
    p = run_dir(run_id) / f"judge_v{version}.jsonl"
    if not p.is_file():
        raise HTTPException(404, f"no judge_v{version}.jsonl")
    return no_cache(JSONResponse(read_judge_file(p)))


@app.get("/api/runs/{run_id}/prompts")
def get_prompts(run_id: str):
    p = read_json(run_dir(run_id) / "prompts.json")
    if p is None:
        raise HTTPException(404, "prompts.json missing")
    return no_cache(JSONResponse(p))


@app.get("/api/runs/{run_id}/contexts/available")
def contexts_available(run_id: str):
    return no_cache(JSONResponse((run_dir(run_id) / "contexts.jsonl").is_file()))


@app.get("/api/runs/{run_id}/contexts")
def get_contexts(run_id: str, who: str | None = None, round: int | None = None, purpose: str | None = None,
                 limit: int = Query(50, ge=1, le=5000), latest: int = 0):
    """Records of contexts.jsonl matching all given filters, in call order.
    `latest=1` returns the last `limit` matches instead of the first.
    Response: {"total": n_matches, "records": [{"index": call_no, "round", "who", "purpose", "user"}, ...]}"""
    if not (run_dir(run_id) / "contexts.jsonl").is_file():
        raise HTTPException(404, "contexts.jsonl missing")
    lines, idxs, total = get_index(run_id, "contexts").query(who or None, round, purpose or None, limit, bool(latest))
    recs = b",".join(b'{"index":%d,"rec":%s}' % (i, ln) for i, ln in zip(idxs, lines))
    return no_cache(Response(b'{"total":%d,"records":[' % total + recs + b"]}", media_type="application/json"))


# --------------------------------------------------------------------------- frontend
if DIST_DIR.is_dir():
    app.mount("/", StaticFiles(directory=DIST_DIR, html=True), name="viewer")
else:
    @app.get("/")
    def no_dist(request: Request):
        return HTMLResponse("<h3>viewer/dist not found</h3><p>Run <code>bash viewer.sh</code> "
                            "(or <code>cd viewer && npm install && npm run build</code>).</p>")


def main():
    global RUNS_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--runs-dir", default=None)
    a = ap.parse_args()
    if a.runs_dir:
        RUNS_DIR = Path(a.runs_dir).resolve()
    print(f"runs dir: {RUNS_DIR}\nserving:  http://{a.host}:{a.port}")
    uvicorn.run(app, host=a.host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
