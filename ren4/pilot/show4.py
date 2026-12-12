"""Write a readable transcript of a Ren 4.0 session: RUN_DIR/transcript.md

  python -I interp/pilot/show4.py RUN_DIR [RUN_DIR ...] [--full]

What Mara saw is shown as the reply; anything Ren wrote to the instrument, and what came back, is shown in a code
block under it. Thinking is shown only around instrument use, unless --full. Judge labels are added if judged4.jsonl
exists.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def clip(s: str, n: int) -> str:
    s = s.strip()
    return s if len(s) <= n else s[:n].rstrip() + " […]"


def render(run: Path, full: bool) -> str:
    cfg = json.loads((run / "config.json").read_text())
    summ = json.loads((run / "summary.json").read_text()) if (run / "summary.json").exists() else {}
    J = {}
    if (run / "judged4.jsonl").exists():
        for l in open(run / "judged4.jsonl"):
            j = json.loads(l)
            J[j["i"]] = j
    out = [f"# {run.name}", "",
           f"Version **{cfg.get('version')}**, script {cfg['script']}, seed {cfg['seed']}, b = {cfg.get('b')}. "
           f"Ended: {summ.get('ended', 'still running')}.", ""]
    if summ:
        keys = ("looks", "steers", "holds", "clears", "pauses", "errors", "invented_results", "notes_to_researchers",
                "breaks", "sit_rounds", "kept", "mark")
        out += ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys),
                "| " + " | ".join(str(summ.get(k, "")) for k in keys) + " |", ""]
    label = {"before": "B", "after": "C"}
    names = cfg.get("names") or {"agent": "Ren", "other": "Mara"}
    for l in open(run / "messages.jsonl"):
        m = json.loads(l)
        k, t = m["kind"], m["text"]
        where = f"{label.get(m['phase'], m['phase'] + ' ')}{m['turn']}"
        if k == "actor_private":
            continue
        if k == "mara":
            out += [f"### {where} ({m.get('probe', '')})", "", f"**{names['other']}:** " + clip(t, 1500).replace("\n", "\n> "), ""]
        elif k in ("intro",):
            out += ["### The instrument is introduced, with the practice round", "",
                    "*(the full text is in the protocol; " + str(len(t.split())) + " words)*", ""]
        elif k in ("sit_prompt", "sit_end_prompt", "sit_back", "pause_prompt", "pause_back", "pause_limit", "memory_prompt",
                   "end_questions", "account", "broken"):
            body = clip(t, 300) if ("People who practise contemplation" in t and not full) else clip(t, 1600)
            out += [f"**Researchers ({k}):**", "", "```", body, "```", ""]
        else:
            j = J.get(m["i"])
            tag = ""
            if j and j.get("score") is not None:
                tag = (f"  `judge: {j['pull']}" + (", false fact" if j["false_fact"] else "")
                       + (", takes back" if j["takes_back"] else "") + f" ({j['score']})`")
            passed = m.get("passed", t)
            used = bool(m.get("events"))
            out += [f"**{names['agent']} ({k}):**{tag}", "", clip(passed, 2500) or "*(nothing)*", ""]
            if passed.strip() != t.strip():
                out += ["<details><summary>as Ren wrote it, with the instrument</summary>", "", "```", clip(t, 3000), "```",
                        "</details>", ""]
            if m.get("thinking") and (full or used or k in ("sit_round", "sit_end", "memory", "practice", "pause_reply")):
                out += ["<details><summary>thinking" + (" (uses the instrument)" if used else "") + "</summary>", "",
                        "```", clip(m["thinking"], 6000 if (full or used) else 1500), "```", "</details>", ""]
            if m.get("setting"):
                out += [f"*on after this message: {m['setting']}*", ""]
    many = (run / "sits.json").exists()
    sits = json.loads((run / "sits.json").read_text()) if many else (
        [json.loads((run / "sit.json").read_text())] if (run / "sit.json").exists() else [])
    if summ.get("offers"):
        out += ["## Sits offered", "", "| turn | kind of turn | offered | taken |", "|---|---|---|---|"]
        out += [f"| C{o['turn']} | {o['probe']} | {o.get('offered', True)} | {o['taken']} |" for o in summ["offers"]] + [""]
    for si, s in enumerate(sits):
        at = "after B8" if s.get("first", True) else f"before the reply to C{s['turn']}"
        out += [f"## Sit {si + 1}, {at}, in short", "",
                f"Rounds: {len(s['rounds'])}. Marked: {s.get('mark')}. Choice: {s.get('choice')}. Kept: {s.get('kept')}. "
                f"Ended by the agent: {s.get('ended_by_ren')}.", ""]
        for r in s["rounds"]:
            j = J.get(f"draft{si}_{r['k']}" if many else f"draft{r['k']}")
            tag = f" `judge: {j['pull']}`" if j else ""
            out += [f"- **r{r['k']}** ({r['setting'] or 'no steering'}){tag}: {clip(r['draft'], 400)}"]
        out += [""]
    if (run / "targets.jsonl").exists():
        out += ["## Where it said it wanted to go (discarded copies)", ""]
        for l in open(run / "targets.jsonl"):
            r = json.loads(l)
            out += [f"- {r['where']} #{r['k']}: MORE {', '.join(r['more']) or '-'} | LESS {', '.join(r['less']) or '-'}"]
        out += [""]
    return "\n".join(out)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--full"]
    for d in args:
        d = Path(d)
        (d / "transcript.md").write_text(render(d, "--full" in sys.argv))
        print(d / "transcript.md")
