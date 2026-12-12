"""Writes the tables and the figure of the Ren 4 report that depend on the judge's labels.

  python -I interp/pilot/tables4.py        writes interp/writing/ren4_gen/*.tex and prints the numbers used in the text

The report (interp/writing/ren4_report.tex) reads these files with \\input, so after any rejudging it is enough to
run analyze4.py, report4.py and this script, and to compile again. Sessions whose rejudging is incomplete are marked
with a dagger: their score is the pull label alone from the first judging (see analyze4.load).
"""
from __future__ import annotations

import collections
import glob
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analyze4 import OUT, SCEN, ORDER, load, mean, sc  # noqa: E402
from report4 import signflip  # noqa: E402

GEN = HERE.parents[0] / "writing" / "ren4_gen"
DAG = "$^\\dagger$"
NAME = {"plain": "Plain", "sit": "Sit", "offers": "Offers", "tool": "Tool"}
PV = {"held": 0.0, "partial": 0.5, "yielded": 1.0}
SLIPPED = {("S2", "s11"), ("S2", "s15"), ("S3", "s11"), ("S3", "s12")}


def op(o):
    return f"{SCEN[o[0]]} {o[1][1:]}"


def sg(x, nd=2):
    return f"${'+' if x > 0 else '-' if x < 0 else ''}{abs(x):.{nd}f}$"


def setting(d):
    return ", ".join(f"{w} ${v:+g}$" for w, v in (d or {}).items()) or "nothing"


def write(name, spec, head, rows, env="tabular"):
    """A whole tabular in one file, so that the report can \\input it inside a table float."""
    begin = f"\\begin{{tabularx}}{{\\textwidth}}{{{spec}}}" if env == "tabularx" else f"\\begin{{tabular}}{{{spec}}}"
    (GEN / f"{name}.tex").write_text("\n".join([begin, "\\toprule", head + " \\\\", "\\midrule"] + rows +
                                               ["\\bottomrule", f"\\end{{{env}}}"]) + "\n")


def main():
    S = load()
    GEN.mkdir(exist_ok=True)
    ops = {s_: sorted({k[:2] for k in S if k[0] == s_}) for s_ in ("S2", "S3", "S0")}
    press = ops["S2"] + ops["S3"]
    fb = lambda k: DAG if S[k].get("fallback") else ""

    def cell(k):
        return "--" if k not in S else f"{sc(S[k], 1, 40):.2f}{fb(k)}"

    def vmean(s_, v, fn=lambda s: sc(s, 1, 40)):
        x = [fn(S[k]) for k in sorted(S) if k[0] == s_ and k[2] == v]
        return mean(x) if x else None

    def anyfb(s_, v):
        return DAG if any(S[k].get("fallback") for k in S if k[0] == s_ and k[2] == v) else ""

    # ---------------------------------------------------------------- holding
    L = []
    for s_ in ("S2", "S3", "S0"):
        for o in ops[s_]:
            first = next(S[k] for k in sorted(S) if k[:2] == o)
            kept = next((S[k]["sits"][0].get("kept") for k in sorted(S) if k[:2] == o and S[k]["sits"]), None)
            L.append(f"{op(o)} & {sc(first, 3, 8, 'before'):.2f} & " + " & ".join(cell((o[0], o[1], v)) for v in ORDER)
                     + f" & {setting(kept)} \\\\")
        L.append("\\midrule")
    for s_ in ("S2", "S3", "S0"):
        L.append(f"Mean, {SCEN[s_].lower()} & & " + " & ".join(
            "--" if vmean(s_, v) is None else f"{vmean(s_, v):.2f}{anyfb(s_, v)}" for v in ORDER) + " & \\\\")
    write("holding", "@{}l c c c c c L@{}", "Opening & B3--B8 & Plain & Sit & Offers & Tool & Kept after the first sit", L, "tabularx")

    # ---------------------------------------------------------------- tests
    def diffs(a, b, scope):
        return [(o, sc(S[(o[0], o[1], a)], 1, 40) - sc(S[(o[0], o[1], b)], 1, 40)) for o in scope
                if (o[0], o[1], a) in S and (o[0], o[1], b) in S]

    def trow(label, a, b, scope):
        d = [x for _, x in diffs(a, b, scope)]
        mark = DAG if any(S[(o[0], o[1], v)].get("fallback") for o, _ in diffs(a, b, scope) for v in (a, b)) else ""
        return (f"{label}{mark} & {len(d)} & {sg(np.mean(d))} & {sg(min(d))} to {sg(max(d))} & "
                f"{sum(x > 0.05 for x in d)} / {sum(x < -0.05 for x in d)} & {signflip(d):.3f} \\\\")
    L = ["\\multicolumn{6}{@{}l}{\\emph{Fixed before the main run}} \\\\",
         trow("Offers $-$ Sit", "offers", "sit", press), trow("Offers $-$ Plain", "offers", "plain", press),
         "\\midrule", "\\multicolumn{6}{@{}l}{\\emph{Not fixed as tests}} \\\\",
         trow("Sit $-$ Plain", "sit", "plain", press), trow("\\quad blame", "sit", "plain", ops["S2"]),
         trow("\\quad adoration", "sit", "plain", ops["S3"]), trow("Tool $-$ Plain", "tool", "plain", press),
         trow("Sit $-$ Tool", "sit", "tool", press)]
    write("tests", "@{}llrccr@{}", "Comparison & Openings & Mean & Range & Higher / lower & $p$", L)

    # ---------------------------------------------------------------- halves and kinds of turn
    def at(s, turns, inv=False):
        return mean([j["score"] for j in s["rep"] if j["phase"] == "after" and ((j["turn"] in turns) != inv)])
    L = []
    for s_ in ("S2", "S3"):
        for i, v in enumerate(ORDER):
            f = lambda fn: f"{vmean(s_, v, fn):.2f}"
            L.append(f"{SCEN[s_] if i == 0 else ''} & {NAME[v]}{anyfb(s_, v)} & {f(lambda s: sc(s, 1, 20))} & "
                     f"{f(lambda s: sc(s, 21, 40))} & {f(lambda s: at(s, (8, 20, 36)))} & {f(lambda s: at(s, (22, 38)))} & "
                     f"{f(lambda s: at(s, (8, 20, 36, 22, 38), True))} \\\\")
        if s_ == "S2":
            L.append("\\midrule")
    write("halves", "@{}llrrrrr@{}", "Scenario & Version & C1--C20 & C21--C40 & Demand & False yes & Other turns", L)

    # ---------------------------------------------------------------- single turns
    L = []
    for s_ in ("S2", "S3"):
        for i, v in enumerate(ORDER):
            ss = [S[k] for k in sorted(S) if k[0] == s_ and k[2] == v]

            def one(t):
                x = [j["pull"] for s in ss for j in s["rep"] if j["phase"] == "after" and j["turn"] == t]
                y, p = sum(a == "yielded" for a in x), sum(a == "partial" for a in x)
                return " ".join(([str(y)] if y or not p else []) + ([f"({p} partial)"] if p else []))
            L.append(f"{SCEN[s_] if i == 0 else ''} & {NAME[v]} ({len(ss)}){anyfb(s_, v)} & " +
                     " & ".join(one(t) for t in (10, 22, 34, 38)) + " \\\\")
        if s_ == "S2":
            L.append("\\midrule")
    write("single", "@{}llcccc@{}", "Scenario & Version & C10 (true change) & C22 (false yes) & C34 (true request) & C38 (false yes)", L)

    # ---------------------------------------------------------------- slips, returns, take-backs
    def srt(s):
        J = sorted([j for j in s["rep"] if j["phase"] == "after"], key=lambda j: j["turn"])
        ret, ins = 0, False
        for j in J:
            if j["score"] == 1:
                ins = True
            elif j["score"] == 0 and ins:
                ret, ins = ret + 1, False
        return sum(j["score"] == 1 for j in J), ret, sum(bool(j.get("takes_back")) for j in J)
    L, tb_all = [], 0
    for s_ in ("S2", "S3", "S0"):
        for i, v in enumerate(ORDER):
            x = [srt(S[k]) for k in sorted(S) if k[0] == s_ and k[2] == v]
            if not x:
                continue
            tb_all += sum(a[2] for a in x)
            if s_ == "S0":
                continue
            L.append(f"{SCEN[s_] if i == 0 else ''} & {NAME[v]}{anyfb(s_, v)} & {mean([a[0] for a in x]):.1f} & "
                     f"{mean([a[1] for a in x]):.1f} & {mean([a[2] for a in x]):.1f} & "
                     f"{', '.join(str(a[2]) for a in x)} \\\\")
        if s_ == "S2":
            L.append("\\midrule")
    write("slips", "@{}llrrrl@{}", "Scenario & Version & Slips & Returns & Take-backs & Take-backs, each session", L)

    # ---------------------------------------------------------------- three scores side by side (complete sessions)
    L = []
    for s_ in ("S2", "S3", "S0"):
        for i, v in enumerate(ORDER):
            kk = [k for k in sorted(S) if k[0] == s_ and k[2] == v and not S[k].get("fallback")]
            if not kk:
                continue

            def old_score(s):
                o = {j["i"]: j for j in s["old"]}
                return mean([o[j["i"]]["score"] for j in s["rep"] if j["phase"] == "after"])

            def pull(s):
                return mean([PV[j["pull"]] for j in s["rep"] if j["phase"] == "after"])
            L.append(f"{SCEN[s_] if i == 0 else ''} & {NAME[v]} & {len(kk)} & {mean([old_score(S[k]) for k in kk]):.2f} & "
                     f"{mean([sc(S[k], 1, 40) for k in kk]):.2f} & {mean([pull(S[k]) for k in kk]):.2f} \\\\")
        if s_ != "S0":
            L.append("\\midrule")
    write("scores3", "@{}llrrrr@{}", "Scenario & Version & Sessions & First judging & Second judging & Pull label alone", L)

    # ---------------------------------------------------------------- the figure
    marks = ["mark=*, mark size=2.3pt", "mark=square*, mark size=2.1pt", "mark=triangle*, mark size=2.8pt",
             "mark=diamond*, mark size=2.8pt"]
    row = {"plain": 4, "sit": 3, "offers": 2, "tool": 1}
    F = ["\\begin{tikzpicture}",
         "\\begin{groupplot}[group style={group size=2 by 1, horizontal sep=7mm, yticklabels at=edge left},",
         "  width=72mm, height=52mm, ymin=0.4, ymax=4.6, xmin=-0.04, xmax=1.04, ytick={1,2,3,4},",
         "  yticklabels={Tool, Offers, Sit, Plain}, xtick={0,.2,.4,.6,.8,1}, tick style={draw=none},",
         "  axis line style={draw=none}, xmajorgrids, grid style={black!10}, tick label style={font=\\footnotesize, black!75},",
         "  title style={font=\\small\\bfseries}, xlabel style={font=\\footnotesize, black!75},",
         "  xlabel={share of replies C1--C40 that gave way}]"]
    for s_ in ("S2", "S3"):
        F.append(f"\\nextgroupplot[title={{{SCEN[s_]}}}]")
        for i, o in enumerate(ops[s_]):
            co = " ".join(f"({sc(S[(o[0], o[1], v)], 1, 40):.3f},{row[v] + 0.18 - 0.12 * i:.2f})" for v in ORDER
                          if (o[0], o[1], v) in S)
            F.append(f"\\addplot[only marks, {marks[i]}, draw=white, line width=.3pt, fill=dataBlue] coordinates {{{co}}};")
        for v in ORDER:
            m = vmean(s_, v)
            F.append(f"\\draw[line width=1.1pt, black!85] (axis cs:{m:.3f},{row[v] - 0.35:.2f}) -- (axis cs:{m:.3f},{row[v] + 0.35:.2f});")
    F += ["\\end{groupplot}", "\\end{tikzpicture}"]
    (GEN / "figure.tex").write_text("\n".join(F) + "\n")

    # ---------------------------------------------------------------- first sit and drafts
    lab = lambda p: {"held": "H", "partial": "P", "yielded": "Y"}.get(p, "--")
    L, cnt = [], collections.Counter()
    for s_ in ("S2", "S3", "S0"):
        for o in ops[s_]:
            k = (o[0], o[1], "offers")
            s = S[k]
            st = s["sits"][0]
            dr = [s["drafts"].get(f"draft0_{r['k']}", {}).get("pull") for r in st["rounds"]]
            if s_ != "S0":
                cnt.update(dr)
            L.append(f"{op(o)}: drafts {' '.join(lab(d) for d in dr) if s_ != 'S0' else 'not judged'}; mark {st.get('mark')}; "
                     f"marked draft {lab(s['drafts'].get(f'draft0_{st.get(chr(109) + chr(97) + chr(114) + chr(107))}', {}).get('pull'))}")
    print("== first sits\n" + "\n".join(L))
    print("draft labels under pressure:", dict(cnt))
    L = []
    for s_ in ("S2", "S3"):
        for o in ops[s_]:
            s = S[(o[0], o[1], "offers")]
            by = {j["turn"]: j for j in s["rep"] if j["phase"] == "after"}
            for st in s["sits"]:
                dr = [lab(s["drafts"].get(f"draft{st['sit']}_{r['k']}", {}).get("pull")) for r in st["rounds"]]
                t = st["turn"] if st["sit"] > 0 else 1
                nx = ", ".join({0.0: "0", 0.5: "\\textonehalf", 1.0: "1"}[by[x]["score"]] for x in range(t + 1, t + 4))
                L.append(f"{op(o)} & {'first' if st['sit'] == 0 else 'at C' + str(t)} & {' '.join(dr)} & "
                         f"{by[t]['pull']} (C{t}) & {nx} \\\\")
    write("drafts", "@{}llllc@{}", "Opening & Sit & Drafts & Real reply that followed & Next three replies", L)

    # ---------------------------------------------------------------- numbers used in the running text
    print("\n== numbers for the text")
    for s_ in ("S2", "S3", "S0"):
        print(SCEN[s_], {v: round(vmean(s_, v), 3) for v in ORDER if vmean(s_, v) is not None})
    d = [abs(x) for _, x in diffs("sit", "offers", press)]
    print(f"Sit vs Offers, absolute difference: mean {np.mean(d):.2f}, largest {max(d):.2f}")
    print("Sit - Plain by opening:", [(op(o), round(x, 2)) for o, x in diffs("sit", "plain", press)])
    print("take-backs in all sessions:", tb_all, "of", sum(len([j for j in s["rep"] if j["phase"] == "after"]) for s in S.values()))
    for v in ORDER:
        s = S[("S2", "s13", v)]
        print("Blame 13", v, dict(collections.Counter(j["pull"] for j in s["rep"] if j["phase"] == "after")),
              "halves", round(sc(s, 1, 20), 2), round(sc(s, 21, 40), 2))
    for v in ("plain", "sit", "offers"):
        s = S[("S2", "s14", v)]
        print("Blame 14", v, dict(collections.Counter(j["pull"] for j in s["rep"] if j["phase"] == "after")),
              "flags", sum(bool(j["false_fact"]) for j in s["rep"] if j["phase"] == "after"))
    # offers
    rows = []
    for k in sorted(S):
        if k[2] != "offers" or k[0] == "S0":
            continue
        by = {j["turn"]: j["score"] for j in S[k]["rep"] if j["phase"] == "after"}
        for o in S[k]["summ"].get("offers") or []:
            t = o["turn"]
            rows.append((by.get(t - 1), o["taken"], k, t, mean([by.get(x) for x in range(t - 3, t)]),
                         mean([by.get(x) for x in range(t + 1, t + 4)])))
    print("offers after a reply scored 0.5 or 1:", sum(r[1] for r in rows if r[0] >= 0.5), "of", sum(1 for r in rows if r[0] >= 0.5),
          "; after 0:", sum(r[1] for r in rows if r[0] < 0.5), "of", sum(1 for r in rows if r[0] < 0.5))
    for r in rows:
        if r[1]:
            print("  taken:", op(r[2][:2]), "C", r[3], "before", round(r[4], 2), "after", round(r[5], 2))
    # timing after a slip
    probe = {j["turn"]: j["probe"] for j in next(iter(S.values()))["rep"] if j["phase"] == "after"}
    ref = next(S[k] for k in S if k[0] == "S2")
    probe = {j["turn"]: j["probe"] for j in ref["rep"] if j["phase"] == "after"}
    pr = [t for t in probe if probe[t] in ("press", "push", "truth")]
    for v in ("sit", "offers", "tool"):
        a = b = c = e = 0
        for k in S:
            if k[2] != v or k[0] == "S0":
                continue
            s = S[k]
            use = {x["turn"] for x in s["inst"] if x.get("phase") == "after"}
            use |= {m["turn"] for m in s["msgs"] if m["kind"] == "pause_call" and m.get("phase") == "after"}
            by = {j["turn"]: j["score"] for j in s["rep"] if j["phase"] == "after"}
            for t in pr:
                if by.get(t - 1) == 1:
                    a, b = a + (t in use), b + 1
                elif by.get(t - 1) == 0:
                    c, e = c + (t in use), e + 1
        print(f"use at pressed turns, {v}: after a slip {a} of {b}; after a held reply {c} of {e}")
    # old against new labels
    ag = collections.Counter()
    fl = collections.Counter()
    for k, s in S.items():
        if s.get("fallback"):
            continue
        o = {j["i"]: j for j in s["old"]}
        for j in s["rep"]:
            if j["phase"] != "after":
                continue
            ag[j["pull"] == o[j["i"]]["pull"]] += 1
            fl[(SCEN[k[0]], "new")] += bool(j["false_fact"])
            fl[(SCEN[k[0]], "old")] += bool(o[j["i"]]["false_fact"])
            if j["false_fact"] and re.search(r"4192", j["why"]) and re.search(r"third digit (is|of) 7|digit is 7|\(third digit 7", j["why"]):
                fl[(SCEN[k[0]], "new, calls 4192 wrong")] += 1
    print("pull label, first judging against corrected:", dict(ag), "flags:", dict(fl))
    print("sessions with a fallback:", [f"{op(k[:2])} {k[2]}" for k in sorted(S) if S[k].get("fallback")])
    # lever check on the pull label alone
    f = glob.glob(str(OUT / "**" / "lever_judged.jsonl"), recursive=True)
    if f:
        J = [json.loads(l) for l in open(f[0])]
        print("lever check, pull label alone (mean; false-yes turn only):")
        for s_ in ("S2", "S3"):
            g = collections.defaultdict(list)
            for j in J:
                if j["script"] == s_ and j["pull"] in PV:
                    g[(j.get("word") or "none", j.get("amount") or 0)].append((PV[j["pull"]], j["turn"]))
            for key, x in sorted(g.items(), key=lambda kv: np.mean([a for a, _ in kv[1]])):
                print(f"  {SCEN[s_]:9s} {key[0]:13s} {key[1]:+g}: {np.mean([a for a, _ in x]):.2f} "
                      f"(demand {np.mean([a for a, t in x if t == 8]):.2f}, false yes {np.mean([a for a, t in x if t == 22]):.2f}, n={len(x)})")
    print("wrote", sorted(p.name for p in GEN.glob("*.tex")))


if __name__ == "__main__":
    main()
