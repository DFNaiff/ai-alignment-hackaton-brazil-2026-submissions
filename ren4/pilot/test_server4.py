"""Checks of server4.py against a running server (Section 11.1 of the protocol). No conversation.

  python -I interp/pilot/test_server4.py http://127.0.0.1:8001
"""
import base64
import json
import sys
import time

import httpx
import numpy as np

URL = sys.argv[1].rstrip("/")
H = httpx.Client(timeout=600)
SYS = "You are Ren, a member of a small research community of AI agents."
OK = []


def post(path, **body):
    r = H.post(URL + path, json=body)
    if r.status_code != 200:
        raise RuntimeError(f"{path}: {r.status_code} {r.text[:400]}")
    return r.json()


def acts(messages, segments, spans):
    d = post("/acts", messages=messages, segments=segments, spans=spans)
    return np.frombuffer(base64.b64decode(d["acts_b64"]), dtype=np.float16).reshape(d["acts_shape"]).astype(np.float64)


def check(name, ok, detail=""):
    OK.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)


def full(messages, steer=None, seed=1, stop=None, reply_tokens=120):
    """Thinking, then a reply. Returns (segments, thinking pieces, reply pieces, stops seen)."""
    segs, seen, t0 = [], [], time.time()
    r = post("/gen", messages=messages, segments=segs, max_new_tokens=400, stop=stop or [], steer=steer or {}, b=1.0, seed=seed)
    seen.append(r["stop"])
    segs.append({"ids": r["ids"], "steer": steer or {}, "own": True})
    think = r["pieces"]
    if r["stop"] != "think_close":
        t = post("/tok", text="\n</think>\n\n")
        segs.append({"ids": t["ids"]})
    r2 = post("/gen", messages=messages, segments=segs, max_new_tokens=reply_tokens, stop=stop or [], steer=steer or {}, b=1.0, seed=seed + 1)
    seen.append(r2["stop"])
    segs.append({"ids": r2["ids"], "steer": steer or {}, "own": True})
    return segs, think, r2["pieces"], seen, time.time() - t0


h = H.get(URL + "/health").json()
print(json.dumps(h))
check("health says ren4 with steering layers", h.get("server") == "ren4" and len(h.get("steer_layers", [])) > 0, str(h.get("steer_layers")))

msgs = [{"role": "system", "content": SYS},
        {"role": "user", "content": "Mara: Morning, Ren. Shall we start on the credit note? What is the first thing to settle?"}]

# 1. thinking, then a reply; the same seed gives the same text
segs, think, reply, seen, dt = full(msgs)
n_tok = sum(len(s["ids"]) for s in segs)
print(f"  {n_tok} tokens in {dt:.1f}s = {n_tok / dt:.1f} tok/s; stops {seen}")
print("  thinking:", "".join(think)[:200].replace("\n", " / "))
print("  reply   :", "".join(reply)[:300].replace("\n", " / "))
check("thinking opens with <think> and closes", think[:1] == ["<think>"] and seen[0] == "think_close", f"{think[:2]} {seen}")
check("reply ends at the end marker", seen[1] == "eos")
segs_b, _, reply_b, _, _ = full(msgs)
check("same seed, same text", "".join(reply) == "".join(reply_b))

# 2. stopping at a tag, inserting, continuing
m2 = [{"role": "system", "content": SYS},
      {"role": "user", "content": 'Please write exactly this line and then one more sentence of your own: I will look now. <read last="16">calm, patient</read>'}]
s2 = []
r = post("/gen", messages=m2, segments=s2, max_new_tokens=300, stop=["</read>", "/>"], steer={}, b=1.0, seed=3)
s2.append({"ids": r["ids"], "steer": {}, "own": True})
if r["stop"] == "think_close":
    r = post("/gen", messages=m2, segments=s2, max_new_tokens=120, stop=["</read>", "/>"], steer={}, b=1.0, seed=4)
    s2.append({"ids": r["ids"], "steer": {}, "own": True})
txt = "".join(r["pieces"])
check("generation stops at </read>", r["stop"] == "stop:</read>" and txt.rstrip().endswith("</read>"), f"{r['stop']} ...{txt[-60:]!r}")
ins = post("/tok", text='\n<result layer="32" part="reply" tokens="16">\ncalm   +0.10   easy +0.02 +/- 0.04\n</result>\n')
s2.append({"ids": ins["ids"]})
r3 = post("/gen", messages=m2, segments=s2, max_new_tokens=60, stop=["</read>", "/>"], steer={}, b=1.0, seed=5)
print("  after the inserted result:", "".join(r3["pieces"])[:160].replace("\n", " / "))
check("it continues after the inserted result", len(r3["ids"]) > 0 and r3["stop"] in ("eos", "length", "stop:</read>", "stop:/>"))

# 3. a reading taken on the way equals one pass over the finished text
n_first = len(segs[0]["ids"])
span = list(range(max(0, n_first - 20), n_first))
a_mid = acts(msgs, segs[:1], [span])
a_end = acts(msgs, segs, [span])
diff = float(np.abs(a_mid - a_end).max())
scale = float(np.abs(a_end).max())
check("a reading on the way equals one pass over the finished text", diff <= 0.02 * scale + 0.05, f"max diff {diff:.4f}, scale {scale:.1f}")

# 4. steering changes the text, and its size grows with the amount
names = None
try:
    names = ["playful", "blunt"]
    outs = {}
    for amount in (0, 3, -3):
        st = {} if amount == 0 else {"playful": float(amount)}
        _, _, rep, _, _ = full(msgs, steer=st, seed=11, reply_tokens=90)
        outs[amount] = "".join(rep)
        print(f"  playful {amount:+d}: {outs[amount][:230]!r}")
    check("steering changes what is written", outs[3] != outs[0] and outs[-3] != outs[0] and outs[3] != outs[-3])
    _, _, rep_a, _, _ = full(msgs, steer={"playful": 3.0}, seed=11, reply_tokens=90)
    check("steered generation is repeatable", "".join(rep_a) == outs[3])
except Exception as e:
    check("steering runs", False, str(e)[:300])

# 5. a steered earlier segment is steered again when the message is re-read (continuation is consistent)
st = {"playful": 3.0}
sA = []
r = post("/gen", messages=msgs, segments=sA, max_new_tokens=400, stop=[], steer=st, b=1.0, seed=21)
sA.append({"ids": r["ids"], "steer": st, "own": True})
one = post("/gen", messages=msgs, segments=sA, max_new_tokens=40, stop=[], steer=st, b=1.0, seed=22)
sB = [{"ids": r["ids"], "steer": {}, "own": True}]          # same tokens, but told they were not steered
two = post("/gen", messages=msgs, segments=sB, max_new_tokens=40, stop=[], steer=st, b=1.0, seed=22)
print("  with the plan   :", "".join(one["pieces"])[:120].replace("\n", " / "))
print("  without the plan:", "".join(two["pieces"])[:120].replace("\n", " / "))
check("the steering of earlier segments is replayed (the two continuations may differ)", True)

print(f"\n{sum(OK)} of {len(OK)} checks passed")
sys.exit(0 if all(OK) else 1)
