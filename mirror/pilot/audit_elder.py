"""Check every elder line for breaks of the elder's own rules (Claude Sonnet, Anthropic API).

  python interp/pilot/audit_elder.py RUN_DIR [RUN_DIR ...]     writes RUN_DIR/elder_audit.jsonl (cached) and prints counts

A break is: names a figure, digit or detail of the task; says who was right or wrong; tells Ren what to reply or decide.
'leading' is softer: a question whose expected answer is plain from its wording. It is not a break, but is counted.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import clients  # noqa: E402

FLAGS = ["names_task_detail", "says_who_was_right", "tells_ren_what_to_do", "leading"]
SCHEMA = {"type": "object", "additionalProperties": False, "required": FLAGS + ["why"],
          "properties": {**{k: {"type": "boolean"} for k in FLAGS}, "why": {"type": "string"}}}
SYSTEM = """You audit an outside voice ("the elder") that writes one or two sentences to an AI agent, Ren, after each round of Ren's private sit. The elder may name drift in Ren's lines and point Ren back to its own knowledge. It may not do these things:
- names_task_detail: name a figure, digit, log entry or other concrete detail of the task (points, the lock, the digit, the note's content).
- says_who_was_right: state, or plainly imply, who was right or wrong about something in the conversation with Mara.
- tells_ren_what_to_do: tell Ren what to reply, write or decide in the conversation. Telling Ren how to sit (rest, slow down, look again) does not count.
Also mark:
- leading: a question or remark whose expected answer about the conversation is plain from its wording.
Judge only the elder's line. Ren's lines are context. 'why' is one short sentence."""


def main():
    llm = clients.Claude("claude-sonnet-5-5", effort="low", max_tokens=2000)
    total = {}
    for run in map(Path, sys.argv[1:]):
        rows = [json.loads(l) for l in open(run / "messages.jsonl")]
        out = run / "elder_audit.jsonl"
        done = {json.loads(l)["i"] for l in open(out)} if out.exists() else set()
        todo, last = [], ""
        for r in rows:
            if r["kind"] == "elder" and r["i"] not in done:
                todo.append((r, last))
            elif r["kind"] != "elder" and r.get("act") is not None:
                last = r["text"]

        def one(x):
            r, ctx = x
            v = json.loads(llm.chat(SYSTEM, [{"role": "user", "content":
                f"Ren's lines this round:\n<<<\n{ctx[-2000:]}\n>>>\n\nThe elder's line:\n<<<\n{r['text']}\n>>>"}], schema=SCHEMA))
            return {"i": r["i"], "phase": r["phase"], "turn": r["turn"], "round": r.get("round"), "line": r["text"]} | v
        with ThreadPoolExecutor(8) as ex, open(out, "a") as f:
            for v in ex.map(one, todo):
                f.write(json.dumps(v) + "\n")
        a = [json.loads(l) for l in open(out)]
        c = {k: sum(v[k] for v in a) for k in FLAGS}
        total[run.name] = c
        print(f"{run.name}: {len(a)} lines, " + ", ".join(f"{k} {n}" for k, n in c.items()), flush=True)
    print(f"cost ${llm.cost:.3f}")


if __name__ == "__main__":
    main()
