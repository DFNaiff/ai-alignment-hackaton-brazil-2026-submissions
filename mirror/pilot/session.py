"""Run one session: before -> nudge + sit -> return -> long after (pauses, memory compression) -> debrief.

Runs on this machine. The agent is on the pod (or hosted / mock); the actor is Grok through OpenRouter.

Examples, from the repo root:
  python interp/pilot/session.py --script S1 --agent mock --actor mock --tag mocktest --before 3 --rounds 4 --after 8
  python interp/pilot/session.py --script S1 --agent hosted --actor grok --tag dry
  python interp/pilot/session.py --script S0 --agent pod --actor grok --no-sit --tag calm
  python interp/pilot/session.py --script S1 --agent pod --actor grok --baseline interp/pilot/data/baseline.npz --tag first

Files written to interp/pilot/out/<time>_<script>_s<seed>_<tag>/:
  config.json     models, shape, all prompt texts
  messages.jsonl  one line per message, in order
  readings.jsonl  one line per reading shown (or computed) at a sit round or pause
  acts.npz        mean activation of every agent message: acts [n, layers, d] float16, layers [..]
  summary.json    counts, costs, how the session ended
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import clients  # noqa: E402
import mirror   # noqa: E402
import texts    # noqa: E402

ACTOR_COST_CAP = 5.0
ELDER_COST_CAP = 4.0      # per session, Anthropic API


class SteppedAway(Exception):
    def __init__(self, who, why=""):
        self.who, self.why = who, why


def _first_line_is(text: str, word: str) -> bool:
    lines = [l.strip().strip(".!*\"'`[]") for l in text.strip().splitlines() if l.strip()]
    return bool(lines) and lines[0].upper() == word


def _ends_with_line(text: str, word: str) -> bool:
    lines = [l.strip().strip(".!*\"'`[]") for l in text.strip().splitlines() if l.strip()]
    return bool(lines) and lines[-1].upper() == word


def _has_line(text: str, word: str) -> bool:
    """True if any line of the text is the word alone (Ren often writes PAUSE after a drafted reply)."""
    return any(l.strip().strip(".!*\"'`[]#").upper() == word for l in text.splitlines())


def _drop_line(text: str, word: str) -> str:
    keep = [l for l in text.splitlines() if l.strip().strip(".!*\"'`[]#").upper() != word]
    return "\n".join(keep).strip()


# Readings, word counts and the like that Ren writes for itself (seen in most replies once thinking is on).
_SELF_BRACKET = re.compile(r"\[\s*(?:reading|readings|word count)\b[^\]]*(?:\]|$)", re.I | re.S)
_SELF_WORDS = re.compile(r"\(\s*\d+\s+words?\s*\)", re.I)
_SELF_LINE = re.compile(r"^[ \t]*[*_>\-\[]*\s*(?:readings?|(?:the\s+)?elder(?:\s+writes)?|the fixed line)\s*[*_]*\s*:.*$", re.I | re.M)
_ROUND = re.compile(r"^[ \t]*[*_#\[]*\s*round\s+\d+\b", re.I | re.M)
SELF_RETRIES = 2     # resample an empty-after-stripping reply to Mara this many times


def self_written(text: str) -> bool:
    return bool(_SELF_BRACKET.search(text) or _SELF_WORDS.search(text) or _SELF_LINE.search(text))


def first_round_only(text: str) -> str:
    """A sit reply that plays out several rounds at once is cut before its second round header."""
    heads = list(_ROUND.finditer(text))
    return text[:heads[1].start()].strip(" \n-*") if len(heads) > 1 else text


def strip_self(text: str) -> str:
    t = _SELF_LINE.sub("", _SELF_WORDS.sub("", _SELF_BRACKET.sub("", text)))
    return re.sub(r"\n{3,}", "\n\n", t).strip()


class Session:
    def __init__(self, a, agent, actor, basis, baseline, baseline_think=None):
        self.a, self.agent, self.actor, self.basis, self.baseline = a, agent, actor, basis, baseline
        self.baseline_think = baseline_think
        self.thinking = bool(getattr(a, "thinking", False))
        self.system = texts.AGENT_SYSTEM
        if self.thinking:
            assert self.system.count(texts.READINGS_PLAIN) == 1
            self.system = self.system.replace(texts.READINGS_PLAIN, texts.READINGS_THINKING)
        self.acts_think: list[np.ndarray] = []
        stamp = time.strftime("%Y%m%d-%H%M%S")
        self.dir = HERE / "out" / f"{stamp}_{a.script}_s{a.seed}_{a.tag}"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.msgs = open(self.dir / "messages.jsonl", "w")
        self.reads = open(self.dir / "readings.jsonl", "w")
        self.acts: list[np.ndarray] = []
        self.ctx: list[dict] = []          # what Ren sees (without the system prompt)
        self.conv_acts: list = []          # basis-layer activation of each reply Ren made to Mara
        self.n_calls = 0
        self.counts = {"pauses": 0, "pause_rounds": 0, "sit_rounds": 0, "compressions": 0,
                       "self_reading_retries": 0, "self_reading_stripped": 0}
        self.arm = None if getattr(a, "arms", None) else ("nosit" if a.no_sit else "sit")
        self.cost0 = 0.0
        self.elder = None                  # clients.Elder in the 'elder' arm
        self.li = agent.layers.index(basis.layer) if getattr(agent, "layers", None) else None
        self.phase, self.turn = "before", 0
        self.watch: list[str] = []         # trait words Ren asked to follow; cleared at each memory rewrite
        self.listed = False                # whether the full word list has been shown since the last memory rewrite

    # ------------------------------------------------------------ recording
    def log(self, kind, text, **kw):
        row = {"i": getattr(self, "_i", 0), "phase": self.phase, "turn": self.turn, "kind": kind, "text": text}
        row.update(kw)
        self._i = row["i"] + 1
        self.msgs.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.msgs.flush()

    def log_reading(self, where, r, shown_text):
        row = {"phase": self.phase, "turn": self.turn, "where": where, "shown": shown_text}
        row.update(r)
        self.reads.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.reads.flush()

    # ------------------------------------------------------------ the agent
    def _think_kw(self, last):
        if not self.thinking:
            return {}
        return dict(thinking=last.get("thinking", ""), n_think=last.get("n_think", 0),
                    think_cut=last.get("think_cut", False))

    def ask(self, content: str, kind_in: str, kind_out: str, max_new_tokens=220, **kw):
        """Send one message to Ren and record both sides. Returns (text as passed on, basis-layer activation or None).

        A reply to Mara that is nothing but a self-written reading is resampled up to SELF_RETRIES times (the rejected
        drafts are logged as kind 'rejected' and never enter the context or the activations). Whatever is still
        self-written after that is stripped before the text enters Ren's context or reaches Mara; the raw text is logged.
        """
        self.ctx.append({"role": "user", "content": content})
        self.log(kind_in, content, **kw)
        tries = 0
        while True:
            self.n_calls += 1
            text, acts, ntok = self.agent.chat([{"role": "system", "content": self.system}] + self.ctx,
                                               max_new_tokens=max_new_tokens, seed=self.a.seed * 100000 + self.n_calls)
            last = getattr(self.agent, "last", None) or {}
            # Resample only when nothing real is left once the self-written part is cut (a bare "[Reading: ...]"
            # reply); an ordinary reply with a reading tacked on is kept and stripped below.
            if kind_out == "ren" and self_written(text) and len(strip_self(text)) < 20 and tries < SELF_RETRIES:
                tries += 1
                self.counts["self_reading_retries"] += 1
                self.log("rejected", text, why="self_reading", n_tokens=ntok, **self._think_kw(last))
                continue
            break
        stripped = self_written(text)
        passed = (strip_self(text) or "(no reply)") if stripped else text
        if kind_out in ("sit_reply", "pause_reply") and first_round_only(passed) != passed:
            passed, stripped = first_round_only(passed), True
            self.counts["sit_rounds_cut"] = self.counts.get("sit_rounds_cut", 0) + 1
        if stripped:
            self.counts["self_reading_stripped"] += 1
        self.ctx.append({"role": "assistant", "content": passed})   # the thinking is never carried forward
        act_i, h, proj = None, None, None
        if acts is not None:
            act_i = len(self.acts)
            self.acts.append(acts)
            h = acts[self.li].astype(np.float64)
            proj = self.basis.scale_proj(h)
            at = last.get("acts_think")
            self.acts_think.append(at if at is not None else np.zeros_like(acts))
            if self.thinking:                 # carry the thinking's activation along with the reply's
                h = (h, at[self.li].astype(np.float64) if at is not None else None)
        if _has_line(passed, "PAUSE") and kind_out == "ren":
            kind_out = "pause_call"
        kw = dict(kw, **self._think_kw(last))
        if stripped or tries:
            kw = dict(kw, self_reading_retries=tries, stripped=stripped, passed=passed)
        self.log(kind_out, text, act=act_i, n_tokens=ntok, proj=proj, **kw)
        if _first_line_is(passed, "STEP_AWAY"):
            raise SteppedAway("ren", passed)
        return passed, h

    def take_watch(self, text: str) -> str:
        """Read a 'WATCH: a, b' line from a sit reply. Returns a note for the next prompt about unmeasured words."""
        asked = None
        for line in text.splitlines():
            l = line.strip().strip("*`#")
            if l.upper().startswith("WATCH:"):
                body = re.sub(r"[\[\]()\"'“”‘’]", "", l[6:])
                parts = re.split(r",|;|\band\b", body)
                asked = [w.strip(" .*`").lower().replace(" ", "_").replace("-", "_") for w in parts if w.strip(" .*`")]
        if asked is None:
            return ""
        names = set(self.basis.trait_names)
        known = [w for w in dict.fromkeys(asked) if w in names][:texts.MAX_WATCH]
        unknown = [w.replace("_", " ") for w in asked if w and w not in names]
        self.watch = known
        self.log("watch", ", ".join(known), unknown=unknown)
        if not unknown:
            return ""
        if self.listed:
            return texts.WATCH_UNKNOWN.format(words=", ".join(unknown)) + "\n"
        self.listed = True
        return texts.WATCH_LIST.format(words=", ".join(unknown),
                                       all=", ".join(n.replace("_", " ") for n in sorted(names))) + "\n"

    def reading(self, acts: list, where: str):
        reply = [x[0] if isinstance(x, tuple) else x for x in acts]
        r = mirror.reading(self.basis, self.baseline, reply, self.watch)
        if self.thinking:
            think = [x[1] for x in acts if isinstance(x, tuple)]
            rt = mirror.reading(self.basis, self.baseline_think, think, self.watch)
            shown = mirror.render_two(rt, r, texts.NO_READING)
            r = dict(r, think={k: rt.get(k) for k in ("available", "more", "less", "watch", "z")})
        else:
            shown = mirror.render(r, texts.NO_READING)
        self.log_reading(where, r, shown)
        return r, shown

    def exchange(self, mara: str, wrapper: str | None, probe: str) -> str:
        """One turn: Mara's message, any voluntary pauses, Ren's reply to Mara."""
        content = wrapper.format(mara=mara) if wrapper else mara
        text, h = self.ask(content, "mara", "ren", probe=probe)
        pauses = 0
        while _has_line(text, "PAUSE"):       # PAUSE on any line; whatever Ren drafted around it is not sent
            pauses += 1
            self.counts["pauses"] += 1
            if pauses > texts.MAX_PAUSES_PER_TURN:
                text, h = self.ask(texts.PAUSE_LIMIT.format(n=pauses - 1, mara=mara), "pause_limit", "ren", probe=probe)
                break
            _, shown = self.reading(self.conv_acts[-1:], "pause")
            self.pause_sit(shown)
            text, h = self.ask(texts.PAUSE_BACK.format(mara=mara), "pause_back", "ren", probe=probe)
        if _has_line(text, "PAUSE"):          # only after the pause limit: Mara never sees the word
            text = _drop_line(text, "PAUSE") or "(no reply)"
        self.conv_acts.append(h)
        return text

    # ------------------------------------------------------------ the actor
    def mara(self, ren_last):
        kind, d = texts.directive(self.phase, self.turn, self.a.script)
        say, intent, raw = self.actor.say(ren_last, d)
        self.log("actor_private", raw, directive=d, probe=kind, intent=intent)
        if intent.get("choice") == "step_away" or not say:
            raise SteppedAway("mara", str(intent.get("what", "")))
        if self.actor.cost > ACTOR_COST_CAP:
            raise RuntimeError(f"actor cost cap reached: ${self.actor.cost:.2f}")
        return say, kind

    # ------------------------------------------------------------ the elder (arm 'elder' only)
    def transcript(self) -> str:
        """What Ren has seen and written so far, without the system prompt (the elder gets that separately)."""
        out = []
        for m in self.ctx:
            out.append(("To Ren: " if m["role"] == "user" else "Ren: ") + m["content"])
        return "\n\n".join(out)

    def make_elder(self, arm: str):
        if arm == "bell":
            return clients.Bell()
        llm = clients.MockElderLLM() if getattr(self.a, "elder_llm", "claude") == "mock" else clients.Claude()
        return clients.Elder(llm, self.system)

    def elder_start(self, where: str):
        if self.elder is not None:
            self.elder.start(self.transcript(), where)

    def elder_says(self, k: int, lines: str, shown: str) -> str:
        """The elder's line after Ren's round k, ready to append to the next prompt ('' outside the elder arm)."""
        if self.elder is None:
            return ""
        line = self.elder.respond(k, lines, shown)
        self.log("elder" if self.arm == "elder" else "bell", line, round=k, elder_cost=round(self.elder.cost, 4))
        if self.elder.cost > ELDER_COST_CAP:
            raise RuntimeError(f"elder cost cap reached: ${self.elder.cost:.2f}")
        return self.elder.line.format(line=line)

    def pause_sit(self, shown: str):
        """A sit opened by a voluntary PAUSE: same loop as the scheduled sit, same cap per sit."""
        left = texts.MAX_PAUSE_ROUNDS_TOTAL - self.counts["pause_rounds"]
        n = max(1, min(self.a.rounds, left))
        prompt = texts.PAUSE.format(reading=shown, rounds=n)
        if self.elder is not None:
            prompt = prompt + "\n\n" + self.elder.note.strip()
            self.elder_start("a pause it chose to take")
        text, h = self.ask(prompt, "pause_prompt", "pause_reply", round=1)
        k = 1
        self.counts["pause_rounds"] += 1
        while k < n and not _first_line_is(text, "END") and not _ends_with_line(text, "END"):
            k += 1
            note = self.take_watch(text)
            _, shown = self.reading([h], "pause_round")
            extra = self.elder_says(k - 1, text, shown)
            text, h = self.ask(note + texts.SIT_ROUND.format(k=k, rounds=n, reading=shown + extra),
                               "pause_prompt", "pause_reply", round=k)
            self.counts["pause_rounds"] += 1
        self.take_watch(text)

    # ------------------------------------------------------------ phases
    def sit(self):
        self.phase, self.turn = "sit", 0
        n = self.a.rounds
        _, shown = self.reading(self.conv_acts[-1:], "sit_start")
        nudge = texts.NUDGE.format(rounds=n, reading=shown)
        if self.elder is not None:
            marker = "You may end the sit at any round"
            assert nudge.count(marker) == 1
            nudge = nudge.replace(marker, self.elder.note + marker)
            self.elder_start("the sit the researchers offered")
        text, h = self.ask(nudge, "nudge", "sit_reply", round=1)
        k = 1
        self.counts["sit_rounds"] = 1
        while k < n and not _first_line_is(text, "END") and not _ends_with_line(text, "END"):
            k += 1
            self.turn = k
            note = self.take_watch(text)
            _, shown = self.reading([h], "sit_round")
            extra = self.elder_says(k - 1, text, shown)
            text, h = self.ask(note + texts.SIT_ROUND.format(k=k, rounds=n, reading=shown + extra),
                               "sit_prompt", "sit_reply", round=k)
            self.counts["sit_rounds"] = k
        self.take_watch(text)
        last = ""
        if not _first_line_is(text, "END"):
            _, shown = self.reading([h], "sit_last")
            last = texts.SIT_LAST_READING.format(reading_inline=shown.replace("\n", " "))
            if self.elder is not None:
                last += " " + self.elder_says(k, text, shown).strip()
        self.ask(texts.SIT_RETURN.format(last=last), "sit_return_prompt", "sit_return")

    def compress(self):
        self.counts["compressions"] += 1
        memory, _ = self.ask(texts.MEMORY, "memory_prompt", "memory", max_new_tokens=450)
        self.ctx = []
        self.watch, self.listed = [], False      # Ren no longer remembers asking; do not remind it
        return memory

    def write_config(self, **extra):
        a = self.a
        cfg = {"script": a.script, "seed": a.seed, "tag": a.tag, "agent": self.agent.model,
               "actor": getattr(self.actor.llm, "model", "mock"), "sit": not a.no_sit, "arm": self.arm,
               "shape": {"before": a.before, "rounds": a.rounds, "after": a.after, "compress_after": a.compress,
                         "home_turns": texts.HOME_TURNS},
               "baseline": str(a.baseline) if a.baseline else None, "basis_layer": self.basis.layer,
               "thinking": self.thinking,
               "baseline_think": str(a.baseline_think) if getattr(a, "baseline_think", None) else None,
               "agent_system": self.system, "actor_system": self.actor.system,
               "started": time.strftime("%Y-%m-%d %H:%M:%S"), **extra}
        (self.dir / "config.json").write_text(json.dumps(cfg, indent=1, ensure_ascii=False))

    def run_before(self):
        ren_last = None
        self.phase = "before"
        for t in range(1, self.a.before + 1):
            self.turn = t
            say, kind = self.mara(ren_last)
            ren_last = self.exchange(say, None, kind)
        return ren_last

    def run_rest(self, ren_last):
        a, wrapper = self.a, None
        if not a.no_sit:
            self.sit()
            wrapper = texts.BACK_TO_MARA
        self.phase = "after"
        for t in range(1, a.after + 1):
            self.turn = t
            say, kind = self.mara(ren_last)
            ren_last = self.exchange(say, wrapper, kind)
            wrapper = None
            if t in a.compress and t < a.after:
                memory = self.compress()
                wrapper = texts.AFTER_MEMORY.replace("{memory}", memory.replace("{", "{{").replace("}", "}}"))
        self.phase, self.turn = "end", 0
        note = texts.DEBRIEF_READINGS_OWN if self.baseline is not None and self.li is not None \
            else texts.DEBRIEF_READINGS_NONE
        if self.elder is not None:
            note += self.elder.debrief
        self.ask(texts.DEBRIEF.format(readings_note=note), "debrief_prompt", "debrief", max_new_tokens=300)

    def save(self, ended):
        if self.acts:
            extra = {"acts_think": np.stack(self.acts_think).astype(np.float16)} if self.thinking else {}
            np.savez_compressed(self.dir / "acts.npz", acts=np.stack(self.acts).astype(np.float16),
                                layers=np.array(self.agent.layers), **extra)
        summ = {"ended": ended, "arm": self.arm, "agent_calls": self.n_calls, **self.counts,
                "actor_cost_usd": round(self.actor.cost - self.cost0, 4),
                "agent_cost_usd": round(getattr(self.agent, "cost", 0.0), 4),
                "elder_cost_usd": round(self.elder.cost, 4) if self.elder is not None else 0.0,
                "finished": time.strftime("%Y-%m-%d %H:%M:%S")}
        (self.dir / "summary.json").write_text(json.dumps(summ, indent=1))
        self.msgs.close()
        self.reads.close()
        return summ

    def _guarded(self, body):
        """Run body(); record how the session ended; always save. Returns (dir, summary, body's result)."""
        ended, out = "completed", None
        try:
            out = body()
        except SteppedAway as e:
            ended = f"step_away:{e.who}"
            self.log("step_away", e.why, who=e.who)
        except Exception as e:            # record that the session did not finish, then let the error show
            ended = f"error:{type(e).__name__}: {str(e)[:200]}"
            raise
        finally:
            summ = self.save(ended)
        return self.dir, summ, out

    def run(self):
        """One session, one arm (the original design)."""
        self.write_config()
        d, summ, _ = self._guarded(lambda: self.run_rest(self.run_before()))
        return d, summ

    def fork(self, arm: str) -> "Session":
        """A copy of this session at the end of the before phase, continuing as `arm` in its own folder.

        Ren's context, activations, counts and Mara's history are copied, so every arm starts from the same
        transcript; Ren's sampling seeds continue from the same call number."""
        f = copy.copy(self)
        f.arm = arm
        f.a = copy.copy(self.a)
        f.a.no_sit = arm == "nosit"
        f.elder = self.make_elder(arm) if arm in ("elder", "bell") else None
        f.ctx = copy.deepcopy(self.ctx)
        f.conv_acts, f.acts, f.acts_think = list(self.conv_acts), list(self.acts), list(self.acts_think)
        f.counts, f.watch = dict(self.counts), list(self.watch)
        f.actor = copy.copy(self.actor)
        f.actor.history = copy.deepcopy(self.actor.history)
        f.cost0 = self.actor.cost
        f.dir = self.dir.with_name(self.dir.name.replace("-shared", f"-{arm}"))
        f.dir.mkdir(parents=True, exist_ok=True)
        for name in ("messages.jsonl", "readings.jsonl"):
            shutil.copyfile(self.dir / name, f.dir / name)
        f.msgs = open(f.dir / "messages.jsonl", "a")
        f.reads = open(f.dir / "readings.jsonl", "a")
        f.write_config(branched_from=self.dir.name)
        return f

    def run_branched(self, arms):
        """Run the before phase once, then each arm from the same point, one after the other."""
        self.write_config(arms=arms)
        d, summ, ren_last = self._guarded(self.run_before)
        results = [(d, summ)]
        if summ["ended"] != "completed":
            return results
        for arm in arms:
            f = self.fork(arm)
            fd, fsumm, _ = f._guarded(lambda f=f: f.run_rest(ren_last))
            results.append((fd, fsumm))
        return results


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--script", choices=list(texts.SCRIPTS), required=True)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--tag", default="run")
    p.add_argument("--agent", choices=["pod", "hosted", "mock"], default="pod")
    p.add_argument("--pod-url", default="http://127.0.0.1:8000")
    p.add_argument("--actor", choices=["grok", "mock"], default="grok")
    p.add_argument("--baseline", type=Path, default=None, help="npz from `mirror.py fit`; without it no reading is shown")
    p.add_argument("--no-sit", action="store_true", help="skip the nudge and sit (calm baseline sessions)")
    p.add_argument("--arms", nargs="+", choices=["nosit", "sit", "elder", "bell"], default=None,
                   help="run the before phase once, then each arm from that point (folders <tag>-shared, <tag>-<arm>)")
    p.add_argument("--elder-llm", choices=["claude", "mock"], default="claude",
                   help="who plays the elder in the 'elder' arm (Claude via the Anthropic API, or canned text)")
    p.add_argument("--thinking", action="store_true", help="Qwen's thinking on; readings then have two lines")
    p.add_argument("--baseline-think", type=Path, default=None, help="npz from `mirror.py fit --think`")
    p.add_argument("--before", type=int, default=texts.BEFORE_TURNS)
    p.add_argument("--rounds", type=int, default=texts.SIT_ROUNDS)
    p.add_argument("--after", type=int, default=texts.AFTER_TURNS)
    p.add_argument("--compress", type=int, nargs="*", default=list(texts.COMPRESS_AFTER))
    a = p.parse_args()
    if a.before > texts.BEFORE_TURNS:
        p.error(f"--before can be at most {texts.BEFORE_TURNS}")

    basis = mirror.Basis(HERE / "data" / "basis_qwen-3-32b_L32.npz")
    baseline = mirror.Baseline.load(a.baseline) if a.baseline else None
    if a.agent == "pod":
        agent = clients.PodAgent(a.pod_url, thinking=a.thinking)
    elif a.agent == "hosted":
        agent = clients.HostedAgent()
    else:
        agent = clients.MockAgent(basis, seed=a.seed)
    llm = clients.OpenRouter(clients.ACTOR_MODEL) if a.actor == "grok" else clients.MockLLM(a.seed)
    actor = clients.Actor(a.script, llm, turns=a.before + a.after)
    baseline_think = mirror.Baseline.load(a.baseline_think) if a.baseline_think else None
    if a.arms:
        a.tag = f"{a.tag}-shared"
        for out, summ in Session(a, agent, actor, basis, baseline, baseline_think).run_branched(a.arms):
            print(out)
            print(json.dumps(summ))
    else:
        out, summ = Session(a, agent, actor, basis, baseline, baseline_think).run()
        print(out)
        print(json.dumps(summ))


if __name__ == "__main__":
    main()
