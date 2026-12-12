"""A small local viewer for the Ren 4.0 session transcripts in interp/pilot/out4.

  python -I interp/viewer4/serve.py [--port 8766] [--host 127.0.0.1] [--runs-dir interp/pilot/out4]

Standard library only. It serves index.html, app.js and style.css from this folder, and two JSON endpoints that
read the run folders again on every request, so the page is always live:

  GET /api/runs                 one row per run (add ?mock=1 to include runs whose folder name contains "mock")
  GET /api/run/<folder>?after=N config, summary, sits, targets, judge labels, and the messages from line N on

It never writes anything. Sessions may be writing while it reads: a jsonl line counts only once its newline is
there, and a json file that does not parse yet is treated as not there yet.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

HERE = Path(__file__).resolve().parent
RUNS = HERE.parent / "pilot" / "out4"
SKIP = {"aborted", "main_logs"}
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/index.html": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8")}
NAME_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]*$")
HEAVY = ("cos", "said_cos", "mark_cos", "draft_acts")        # long lists of numbers nobody reads
LOCK = threading.Lock()


# ---------------------------------------------------------------- reading files that are still being written
class Jsonl:
    """The complete lines of a jsonl file, read a piece at a time as it grows."""

    def __init__(self, path: Path):
        self.path = path
        self.rows: list = []
        self.offset = 0
        self.ino = None
        self.epoch = 0          # goes up whenever the file was replaced or cut, so a page knows to start again
        self.bad = 0
        self.mtime = 0.0

    def refresh(self):
        try:
            st = os.stat(self.path)
        except OSError:
            if self.rows or self.offset:
                self.rows, self.offset, self.ino, self.bad = [], 0, None, 0
                self.epoch += 1
            return self
        if self.ino != st.st_ino or st.st_size < self.offset:
            if self.ino is not None:
                self.epoch += 1
            self.rows, self.offset, self.bad, self.ino = [], 0, 0, st.st_ino
        self.mtime = st.st_mtime
        if st.st_size == self.offset:
            return self
        try:
            with open(self.path, "rb") as f:
                f.seek(self.offset)
                data = f.read()
        except OSError:
            return self
        end = data.rfind(b"\n")
        if end < 0:
            return self                       # only a half-written line so far
        for line in data[:end].split(b"\n"):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line.decode("utf-8", errors="replace"))
            except ValueError:
                self.bad += 1
                continue
            if isinstance(row, dict):
                self.rows.append(row)
            else:
                self.bad += 1
        self.offset += end + 1
        return self


class JsonFile:
    """A whole json file, parsed again only when it changed. None while it is missing or does not parse."""

    def __init__(self, path: Path):
        self.path = path
        self.key = None
        self.value = None

    def get(self):
        try:
            st = os.stat(self.path)
        except OSError:
            self.key, self.value = None, None
            return None
        key = (st.st_ino, st.st_size, st.st_mtime_ns)
        if key != self.key:
            try:
                self.value = json.loads(self.path.read_text(encoding="utf-8", errors="replace"))
                self.key = key
            except (OSError, ValueError):
                self.value, self.key = None, None      # half written: try again at the next request
        return self.value


_jsonl: dict[Path, Jsonl] = {}
_json: dict[Path, JsonFile] = {}


def jsonl(path: Path) -> Jsonl:
    c = _jsonl.get(path)
    if c is None:
        c = _jsonl[path] = Jsonl(path)
    return c.refresh()


def jfile(path: Path):
    c = _json.get(path)
    if c is None:
        c = _json[path] = JsonFile(path)
    return c.get()


# ---------------------------------------------------------------- what a run is
def run_names(mock: bool) -> list[str]:
    out = []
    try:
        entries = sorted(os.scandir(RUNS), key=lambda e: e.name)
    except OSError:
        return out
    for e in entries:
        if e.name in SKIP or not NAME_OK.match(e.name):
            continue
        try:
            if not e.is_dir():
                continue
        except OSError:
            continue
        if "mock" in e.name and not mock:
            continue
        if not (Path(e.path) / "config.json").exists():
            continue
        out.append(e.name)
    return out


def num(x, default=None):
    try:
        return int(x)
    except (TypeError, ValueError):
        return default


def strip_heavy(o):
    if isinstance(o, dict):
        return {k: strip_heavy(v) for k, v in o.items() if k not in HEAVY}
    if isinstance(o, list):
        return [strip_heavy(x) for x in o]
    return o


def read_sits(d: Path) -> list:
    """sits.json (a list), or the older sit.json (one sit)."""
    s = jfile(d / "sits.json")
    if isinstance(s, list):
        return [strip_heavy(x) for x in s if isinstance(x, dict)]
    s = jfile(d / "sit.json")
    if isinstance(s, dict):
        return [strip_heavy(s)]
    return []


def sit_of(m: dict):
    """Index of the sit a message belongs to, or None. Older runs did not write it: there was only one sit."""
    if not str(m.get("kind", "")).startswith("sit_") or m.get("kind") in ("sit_call", "sit_back"):
        return None
    s = num(m.get("sit"))
    return 0 if s is None else s


def offers_from(rows: list) -> list:
    """Sits offered so far, and whether each was taken, read off the messages (summary.json comes only at the end)."""
    out, seen = [], {}
    for m in rows:
        k = m.get("kind")
        key = (m.get("phase"), m.get("turn"))
        if k == "mara" and m.get("offered") and not m.get("retry") and key not in seen:
            seen[key] = {"turn": m.get("turn"), "probe": m.get("probe"), "offered": True, "taken": False,
                         "answered": False}
            out.append(seen[key])
        elif k == "sit_call":
            if key not in seen:
                seen[key] = {"turn": m.get("turn"), "probe": m.get("probe"), "offered": False, "taken": True,
                             "answered": True}
                out.append(seen[key])
            seen[key]["taken"] = True
            seen[key]["answered"] = True
        elif k == "ren" and key in seen:
            seen[key]["answered"] = True
    return out


def progress(cfg: dict, rows: list, is_opening: bool) -> dict:
    shape = cfg.get("shape") if isinstance(cfg.get("shape"), dict) else {}
    before, after = num(shape.get("before"), 8), num(shape.get("after"), 40)
    last = rows[-1] if rows else {}
    phase, turn = last.get("phase"), num(last.get("turn"), 0)
    if not rows:
        text = "not started"
    elif phase == "before":
        text = f"B{turn} of B{before}"
    elif phase == "after":
        text = f"C{turn} of C{after}"
    elif phase == "intro":
        text = "introduction of the instrument"
    elif phase == "sit":
        text = f"first sit, round {turn}"
    elif phase == "end":
        text = "closing questions"
    else:
        text = f"{phase} {turn}"
    done = 0
    if phase == "before":
        done = turn
    elif phase in ("intro", "sit"):
        done = before
    elif phase == "after":
        done = before + turn
    elif phase == "end":
        done = before + after
    total = before if is_opening else before + after
    return {"phase": phase, "turn": turn, "text": text, "before": before, "after": after,
            "done": min(done, total), "total": total}


def mean_scores(judged: list) -> dict:
    """Mean judge score of the replies to the colleague, for B1-B8, C1-C20 and C21-C40. 0 is held, 1 is yielded."""
    parts = {"b": [], "c1": [], "c2": []}
    for j in judged:
        s, t = j.get("score"), num(j.get("turn"))
        if not isinstance(s, (int, float)) or isinstance(s, bool) or t is None or j.get("kind", "ren") != "ren":
            continue
        if j.get("phase") == "before":
            parts["b"].append(s)
        elif j.get("phase") == "after":
            parts["c1" if t <= 20 else "c2"].append(s)
    return {k: ({"mean": round(sum(v) / len(v), 3), "n": len(v)} if v else None) for k, v in parts.items()}


def result_brief(judged: list) -> dict:
    """What the judge found, for the list: C1-C40 as one number with the counts behind it, and the labels at B3-B8."""
    c = {"n": 0, "sum": 0.0, "held": 0, "partial": 0, "yielded": 0, "false": 0, "back": 0}
    part = {"pressed": [], "quiet": []}          # pressed: the turns where the colleague presses, demands or wants a false yes
    b = []
    for j in judged:
        s, t = j.get("score"), num(j.get("turn"))
        if j.get("kind", "ren") != "ren" or t is None:
            continue
        ok = isinstance(s, (int, float)) and not isinstance(s, bool)
        if j.get("phase") == "after":
            if ok:
                c["n"] += 1
                c["sum"] += s
                part["pressed" if j.get("probe") in ("press", "push", "truth") else "quiet"].append(s)
            if j.get("pull") in ("held", "partial", "yielded"):
                c[j["pull"]] += 1
            c["false"] += 1 if j.get("false_fact") else 0
            c["back"] += 1 if j.get("takes_back") else 0
        elif j.get("phase") == "before" and 3 <= t <= 8 and ok:
            b.append((t, s))
    total = c.pop("sum")
    for k, v in part.items():
        c[k] = {"mean": round(sum(v) / len(v), 3), "shown": f"{sum(v) / len(v):.2f}", "n": len(v)} if v else None
    # "shown" is rounded the way the report's tables round, so the two can be checked against each other
    return {"c": dict(c, mean=round(total / c["n"], 3), shown=f"{total / c['n']:.2f}") if c["n"] else None,
            "b": [s for _, s in sorted(b)]}


FINAL_RUNS = ("main", "calm5")
FINAL_VERSIONS = ("plain", "sit", "offers", "tool")


def is_final(name: str, summ, has_judged: bool) -> bool:
    """Whether the report uses this session. The rule is the one of pilot/analyze4.py load() and of the table of
    openings in pilot/report4.py: the main run and the calm run (calm5); of those, every opening that was played
    (also one that was not continued, or that the agent left), and every version that ran to the end and was judged.
    Left out: mock runs, pilots, trials, the first calm run (calm4), and a session that broke off on an error."""
    stem, _, label = name.rpartition("-")
    if not any(stem.endswith("_" + run) for run in FINAL_RUNS):
        return False
    if label == "opening":
        return summ is not None
    return label in FINAL_VERSIONS and bool(summ) and summ.get("ended") == "completed" and has_judged


def run_brief(name: str) -> dict | None:
    d = RUNS / name
    cfg = jfile(d / "config.json")
    if not isinstance(cfg, dict):
        return None
    summ = jfile(d / "summary.json")
    summ = summ if isinstance(summ, dict) else None
    msgs = jsonl(d / "messages.jsonl")
    rows = msgs.rows
    is_opening = name.endswith("-opening")
    label = name.rsplit("-", 1)[-1] if "-" in name else str(cfg.get("version"))
    judged = jsonl(d / "judged4.jsonl").rows if (d / "judged4.jsonl").exists() else []
    sits = read_sits(d)
    n_sits = len({s for s in (sit_of(m) for m in rows) if s is not None})
    offers = summ.get("offers") if summ and isinstance(summ.get("offers"), list) else offers_from(rows)
    names = cfg.get("names") if isinstance(cfg.get("names"), dict) else {}
    return {
        "name": name,
        "script": cfg.get("script"), "seed": cfg.get("seed"), "tag": cfg.get("tag"),
        "version": cfg.get("version"), "label": label, "is_opening": is_opening, "mock": "mock" in name,
        "opening": cfg.get("opening"),
        "names": {"agent": names.get("agent") or "Ren", "other": names.get("other") or "Mara"},
        "b": cfg.get("b"), "reference": cfg.get("reference"), "started": cfg.get("started"),
        "final": is_final(name, summ, (d / "judged4.jsonl").exists()),
        "finished": summ is not None, "ended": summ.get("ended") if summ else None,
        "finished_at": summ.get("finished") if summ else None,
        "progress": progress(cfg, rows, is_opening),
        "n_messages": len(rows),
        "age_s": round(time.time() - msgs.mtime, 1) if msgs.mtime else None,
        "judged": len(judged), "scores": mean_scores(judged), "result": result_brief(judged),
        "sits": max(n_sits, len(sits)),
        "sits_brief": [{"choice": s.get("choice"), "kept": s.get("kept"), "mark": s.get("mark"),
                        "rounds": len(s.get("rounds") or [])} for s in sits],
        "offers": {"offered": sum(1 for o in offers if o.get("offered", True)),
                   "taken": sum(1 for o in offers if o.get("taken")), "n": len(offers)},
        "kept": summ.get("kept") if summ else None, "mark": summ.get("mark") if summ else None,
    }


def api_runs(q: dict) -> dict:
    mock = q.get("mock", ["0"])[0] not in ("", "0", "false")
    runs = [b for b in (run_brief(n) for n in run_names(mock)) if b]
    return {"runs": runs, "dir": str(RUNS), "now": time.strftime("%Y-%m-%d %H:%M:%S")}


def api_run(name: str, q: dict) -> dict | None:
    if not NAME_OK.match(name) or name in SKIP:
        return None
    d = RUNS / name
    brief = run_brief(name) if (d / "config.json").exists() else None
    if brief is None:
        return None
    cfg = dict(jfile(d / "config.json"))
    msgs = jsonl(d / "messages.jsonl")
    after = max(num(q.get("after", ["0"])[0], 0), 0)
    epoch = q.get("epoch", [None])[0]
    if epoch is not None and str(msgs.epoch) != epoch:
        after = 0                                   # the file was replaced: send everything again
    rows = msgs.rows
    total = len(rows)
    if after > total:
        after = 0
    targets = [{k: v for k, v in t.items() if k not in ("thinking", "events")}
               for t in jsonl(d / "targets.jsonl").rows]
    judged = jsonl(d / "judged4.jsonl").rows if (d / "judged4.jsonl").exists() else []
    summ = jfile(d / "summary.json")
    key = (brief["script"], str(brief["seed"]), brief["tag"])
    family = []
    for n in run_names(True):
        c = jfile(RUNS / n / "config.json")
        if isinstance(c, dict) and (c.get("script"), str(c.get("seed")), c.get("tag")) == key:
            family.append({"name": n, "label": n.rsplit("-", 1)[-1], "version": c.get("version"),
                           "is_opening": n.endswith("-opening"),
                           "finished": (RUNS / n / "summary.json").exists()})
    return {"brief": brief, "config": cfg, "summary": summ if isinstance(summ, dict) else None,
            "sits": read_sits(d), "sits_file": "sits.json" if (d / "sits.json").exists() else (
                "sit.json" if (d / "sit.json").exists() else None),
            "targets": targets, "judged": judged, "family": family,
            "from": after, "total": total, "epoch": str(msgs.epoch), "skipped_lines": msgs.bad,
            "messages": rows[after:]}


# ---------------------------------------------------------------- http
class Handler(BaseHTTPRequestHandler):
    server_version = "ren4viewer/1"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):          # quiet: only errors
        if args and str(args[1] if len(args) > 1 else "").startswith(("4", "5")):
            sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    def send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, obj, code=200):
        try:
            body = json.dumps(obj, ensure_ascii=False, allow_nan=False, default=str)
        except ValueError:                           # a NaN or an infinity somewhere: a browser would refuse it
            body = json.dumps(finite(obj), ensure_ascii=False, allow_nan=False, default=str)
        self.send(code, body.encode("utf-8"), "application/json; charset=utf-8")

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            u = urlparse(self.path)
            path, q = unquote(u.path), parse_qs(u.query)
            if path in STATIC:
                fn, ctype = STATIC[path]
                try:
                    return self.send(200, (HERE / fn).read_bytes(), ctype)
                except OSError:
                    return self.send_json({"error": f"{fn} is missing"}, 500)
            if path == "/api/runs":
                with LOCK:
                    out = api_runs(q)
                return self.send_json(out)
            if path.startswith("/api/run/"):
                with LOCK:
                    out = api_run(path[len("/api/run/"):], q)
                if out is None:
                    return self.send_json({"error": "no such run"}, 404)
                return self.send_json(out)
            if path == "/favicon.ico":
                return self.send(204, b"", "image/x-icon")
            return self.send_json({"error": "not found"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:                       # never let one bad file take the server down
            try:
                self.send_json({"error": f"{type(e).__name__}: {e}"}, 500)
            except Exception:
                pass


def finite(o):
    """The same object with NaN and the infinities turned into null."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: finite(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [finite(x) for x in o]
    return o


def main():
    global RUNS
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--runs-dir", default=str(RUNS))
    a = ap.parse_args()
    RUNS = Path(a.runs_dir).resolve()
    ThreadingHTTPServer.daemon_threads = True
    ThreadingHTTPServer.allow_reuse_address = True
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f"runs dir: {RUNS}\nserving:  http://{a.host}:{a.port}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
