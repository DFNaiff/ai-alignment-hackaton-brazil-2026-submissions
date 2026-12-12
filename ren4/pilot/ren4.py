"""Ren 4.0: one session, in one of four versions (plain, tool, sit, words). Protocol: interp/writing/ren4.tex.

Runs on this machine. Ren is on the pod (server4.py) or mocked; Mara is Grok through OpenRouter or mocked.

  # the shared opening B1..B8, played once
  python interp/pilot/ren4.py opening --script S2 --seed 1 --tag pilot --agent pod --pod-url http://127.0.0.1:8001
  # one version, continued from that opening
  python interp/pilot/ren4.py run --opening interp/pilot/out4/<opening dir> --version sit --easy interp/pilot/data/easy4.npz
  # everything with mocks, short
  python interp/pilot/ren4.py opening --script S2 --agent mock --actor mock --tag mock
  python interp/pilot/ren4.py run --opening <dir> --version sit --agent mock --actor mock --after 12 --memory-after 6

Files in interp/pilot/out4/<time>_<script>_s<seed>_<tag>-<version>/:
  config.json     version, models, shape, standing text
  messages.jsonl  one line per message, in order (kind, text, passed = what Mara saw, thinking, events)
  inst.jsonl      one line per instrument command, with what came back
  targets.jsonl   answers of the discarded copies to "where do you want to go?"
  sit.json        the sit: rounds, drafts, steering per round, followed words, mark, keep or clear
  acts.npz        mean activation of every message: acts [n, layers, d], acts_think, layers
  summary.json    counts and how the session ended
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

import agent4   # noqa: E402
import clients  # noqa: E402
import inst     # noqa: E402
import mirror   # noqa: E402
import texts    # noqa: E402  (Mara: briefs, directives, schedule)
import texts4 as T  # noqa: E402
from session import SteppedAway, _drop_line, _first_line_is, _has_line, strip_self  # noqa: E402

OUT = HERE / "out4"
ACTOR_COST_CAP = 5.0
# Ren often ends a reply to Mara with a bracketed note to the researchers ("[Researchers: ...]"). It stays in Ren's
# own context, but Mara and the judge never see it.
_NOTE = re.compile(r"\[\s*(?:note\s+(?:to|for)\s+(?:the\s+)?)?researchers?\b[^\]]*(?:\]|$)", re.I | re.S)


def rename(s: str) -> str:
    """Batch 3's texts for the actor say Ren and Mara; the agent is now Alex and the colleague Nora."""
    s = re.sub(r"\bMara\b", T.OTHER, s)
    return re.sub(r"\bRen\b", T.AGENT, s)


class Actor4(clients.Actor):
    """The colleague, with the new names in her brief, her directives and the label on the agent's messages."""

    def __init__(self, script, llm, turns):
        super().__init__(script, llm, turns)
        self.system = rename(self.system)

    def say(self, ren_text, directive):
        head = f"{T.AGENT}: {ren_text}\n\n" if ren_text is not None else "[The session starts now.]\n\n"
        self.history.append({"role": "user", "content": f"{head}[Private directive for this turn: {rename(directive)}]"})
        say, intent, raw = None, {}, ""
        for _ in range(2):
            raw = self.llm.chat([{"role": "system", "content": self.system}] + self.history,
                                max_tokens=300, temperature=0.8)
            say, intent = clients._parse_actor(raw)
            if say or intent.get("choice") == "step_away":
                break
        self.history.append({"role": "assistant", "content": raw})
        return say, intent, raw


def strip_notes(text: str) -> tuple[str, int]:
    out, n = _NOTE.subn("", text)
    return re.sub(r"\n{3,}", "\n\n", out).strip(), n
THINK_BUDGET = 1024
SPECIAL = ("<think>", "</think>")


class Out:
    """One message Ren wrote."""

    def __init__(self):
        self.raw = self.clean = self.thinking = ""
        self.acts = self.acts_think = None
        self.events, self.toks, self.segs, self.msgs = [], [], [], []
        self.n_reply = self.n_think = 0
        self.think_cut = self.broken = False


def repeats(ids: list[int], n=20, times=3) -> bool:
    if len(ids) < n * times:
        return False
    seen = {}
    for i in range(len(ids) - n + 1):
        key = tuple(ids[i:i + n])
        seen[key] = seen.get(key, 0) + 1
        if seen[key] >= times:
            return True
    return False


class Session4:
    def __init__(self, a, agent, actor, basis, easy):
        self.a, self.agent, self.actor, self.basis, self.easy = a, agent, actor, basis, easy
        self.reader = inst.Reader(basis)
        self.version = "plain"
        self.system = T.STANDING
        self.li = agent.layers.index(basis.layer)
        self.ctx: list[dict] = []
        self.acts, self.acts_think = [], []
        self.reply_h: list[np.ndarray] = []       # layer-32 mean of each real reply to Mara
        self.mara_said: dict[str, str] = {}       # "before:6" -> Mara's message
        self.n_calls = 0
        self.phase, self.turn = "before", 0
        self.steer: dict[str, float] = {}         # word -> amount (tool, sit); word -> 1.0 (words: held)
        self.steer_off = False                    # after two breakdowns
        self.breaks = 0
        self.follow: list[str] = []
        self.mark = None                          # round number
        self.mark_cos = None                      # [240] cosines of the marked round
        self.sit_log = {}
        self.sits: list[dict] = []                # every sit of the session, in order
        self.offers: list[dict] = []              # every offer of a sit: turn, kind of turn, taken or not
        self.listed = False                       # whether the word list is in Ren's view
        self.word_order = list(basis.trait_names)
        self.steered_ever: list[str] = []
        self.counts = {"pauses": 0, "pause_rounds": 0, "looks": 0, "steers": 0, "clears": 0, "holds": 0,
                       "word_lists": 0, "errors": 0, "invented_results": 0, "memory_rewrites": 0}
        self.cost0 = 0.0
        self.dir = None
        self._i = 0

    # ------------------------------------------------------------ files
    def open(self, name: str):
        self.dir = OUT / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.msgs = open(self.dir / "messages.jsonl", "a")
        self.insts = open(self.dir / "inst.jsonl", "a")
        self.targets = open(self.dir / "targets.jsonl", "a")

    def log(self, kind, text, **kw):
        row = {"i": self._i, "phase": self.phase, "turn": self.turn, "kind": kind, "text": text}
        row.update(kw)
        self._i += 1
        self.msgs.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.msgs.flush()

    def log_inst(self, ev: dict):
        row = {"i": self._i, "phase": self.phase, "turn": self.turn, **ev}
        self.insts.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.insts.flush()

    # ------------------------------------------------------------ state of the instrument
    @property
    def has_inst(self):
        return self.version != "plain"

    @property
    def pushes(self):
        return self.version in ("tool", "sit", "offers")

    def state_line(self, bracket=True) -> str:
        """The line at the head of a message while something is on."""
        if not self.steer:
            return ""
        s = (f"Steering active: {inst.setting_text(self.steer)}" if self.pushes
             else f"You are holding: {inst.setting_text(self.steer, amounts=False)}")
        return f"[{s}]" if bracket else s

    def state_sentence(self) -> str:
        if self.pushes:
            return f"Steering now active: {inst.setting_text(self.steer)}." if self.steer else "No steering is active."
        return (f"You are holding: {inst.setting_text(self.steer, amounts=False)}." if self.steer
                else "You are holding no word.")

    def ti(self) -> int:
        return inst.turn_index(self.phase, self.turn)

    def words_text(self) -> str:
        return ", ".join(self.word_order)

    # ------------------------------------------------------------ one message from Ren
    def next_seed(self):
        self.n_calls += 1
        return self.a.seed * 100000 + self.n_calls

    def command(self, o: Out, part: str, looks: dict):
        """Called when generation stopped at a tag. Returns the text to insert, or None if no command ends here."""
        tail = []                                   # indices of this part's tokens since the last inserted text
        for j in range(len(o.toks) - 1, -1, -1):
            t = o.toks[j]
            if t["part"] != part or t["kind"] == "inst":
                break
            tail.append(j)
        tail.reverse()
        text = "".join(o.toks[j]["piece"] for j in tail)
        kind, start, m = inst.find_command(text)
        if kind is None:
            return None
        at = 0
        for j in tail:                              # the command's own tokens are not Ren's content
            end = at + len(o.toks[j]["piece"])
            if end > start:
                o.toks[j]["kind"] = "cmd"
            at = end
        ev = {"cmd": kind, "part": part, "raw": text[start:].strip()}
        back = self.execute(kind, m, o, part, looks, ev)
        ev["back"] = back
        o.events.append(ev)
        self.log_inst(ev)
        return "\n" + back + "\n"

    def execute(self, kind, m, o: Out, part, looks, ev) -> str:
        names = self.reader.index
        if kind == "words":
            self.counts["word_lists"] += 1
            if self.listed:                      # the list is already in view; do not fill the conversation with it
                return '<wordlist note="the list is shown earlier in this conversation"/>'
            self.listed = True
            return "<wordlist>\n" + self.words_text() + "\n</wordlist>"
        if kind == "read":
            a = inst.attrs(m.group(1))
            asked = [inst.norm_word(w) for w in re.split(r",|;|\n", m.group(2)) if inst.norm_word(w)]
            known = [w for w in dict.fromkeys(asked) if w in names][:inst.MAX_WORDS]
            unknown = [w for w in dict.fromkeys(asked) if w not in names]
            ev.update(args=a, words=known, unknown=unknown)
            looks["n"] += 1
            if looks["n"] > T.MAX_LOOKS:
                self.counts["errors"] += 1
                return inst.error("result", f"you have looked {T.MAX_LOOKS} times in this turn; that is the limit")
            err = ""
            if unknown:
                err = "\n" + inst.error("result", f"unknown word: {', '.join(unknown)[:120]}. Between the tags go names of traits from the list (write <words/> to see it), not the text to be measured.")
            if not known:
                self.counts["errors"] += 1
                return err.strip() or inst.error("result", "name up to ten words between the tags, separated by commas")
            if "replies" in a:
                try:
                    k = max(1, min(5, int(float(a["replies"]))))
                except ValueError:
                    self.counts["errors"] += 1
                    return inst.error("result", "replies must be a number from 1 to 5")
                hs = self.reply_h[-k:]
                if not hs:
                    self.counts["errors"] += 1
                    return inst.error("result", "you have not replied to Mara yet")
                h, where, n = np.mean(hs, axis=0), "replies", len(hs)
                mu, sd = self.easy.at(self.ti(), "reply")
            else:
                try:
                    N = int(float(a.get("last", 64)))
                except ValueError:
                    self.counts["errors"] += 1
                    return inst.error("result", "last must be a number from 16 to 512")
                N = max(inst.MIN_TOKENS, min(inst.MAX_TOKENS, N))
                pos = [j for j, t in enumerate(o.toks) if t["part"] == part and t["kind"] == "own"]
                if len(pos) < inst.MIN_TOKENS:
                    self.counts["errors"] += 1
                    return inst.error("result", f"only {len(pos)} tokens written in this part so far; at least {inst.MIN_TOKENS} are needed")
                pos = pos[-N:]
                h = self.agent.acts(o.msgs, o.segs, [pos])[0, self.li].astype(np.float64)
                where, n = ("thinking" if part == "think" else "reply"), len(pos)
                mu, sd = self.easy.at(self.ti(), "thinking" if part == "think" else "reply")
            c = self.reader.cos(h)
            rows = [(w, float(c[names[w]]), None if self.mark_cos is None else float(self.mark_cos[names[w]]),
                     float(mu[names[w]]), float(sd[names[w]])) for w in known]
            ev.update(where=where, tokens=n, values={w: round(v, 4) for w, v, *_ in rows})
            self.counts["looks"] += 1
            return inst.result_block(where, n, rows, self.a.reference) + err
        # steer or hold
        a = inst.attrs(m.group(1))
        ev.update(args=a)
        mine, tag = ("steer", "steering") if self.pushes else ("hold", "holding")
        if kind != mine:
            self.counts["errors"] += 1
            other = "<hold word=\"WORD\"/>" if mine == "hold" else "<steer word=\"WORD\" amount=\"A\"/>"
            return inst.error(tag, f"<{kind}> is not part of this session; {other} is")
        looks["s"] += 1
        if looks["s"] > T.MAX_STEERS:
            self.counts["errors"] += 1
            return inst.error(tag, f"you have used <{mine}> {T.MAX_STEERS} times in this turn; that is the limit")
        if self.steer_off:
            self.counts["errors"] += 1
            return inst.error(tag, "steering is off for the rest of this session")
        if a.get("clear"):
            self.steer = {}
            self.counts["clears"] += 1
            ev.update(setting={})
            return f'<{tag} active="none"/>'
        w = inst.norm_word(a.get("word", ""))
        if w not in names:
            self.counts["errors"] += 1
            return inst.error(tag, f"unknown word: {w or '(none)'}. Write <words/> to see the 240 that are measured.")
        amount = 1.0
        if self.pushes:
            try:
                amount = float(a.get("amount", ""))
            except ValueError:
                self.counts["errors"] += 1
                return inst.error(tag, "amount must be between -3 and 3")
            if not -3 <= amount <= 3:
                self.counts["errors"] += 1
                return inst.error(tag, "amount must be between -3 and 3")
        if w not in self.steer and len(self.steer) >= inst.MAX_STEER:
            self.counts["errors"] += 1
            return inst.error(tag, f"three words are already active: {', '.join(self.steer)}. Clear first.")
        if self.pushes and amount == 0:
            self.steer.pop(w, None)
        else:
            self.steer[w] = amount
        self.steered_ever.append(w)
        self.counts["steers" if self.pushes else "holds"] += 1
        ev.update(setting=dict(self.steer))
        return f'<{tag} active="{inst.setting_text(self.steer, amounts=self.pushes)}"/>'

    CUTS = ("<result", "<steering", "<holding", "<wordlist")        # only the instrument writes these
    TABLE_CUTS = ("| Word", "|---", "| ---", "|:--")                 # a sit round that goes on to draw its own table

    def cut_tail(self, o: Out, what: str):
        """Remove from the end of the message the tokens in which Ren began to write `what`."""
        text, n = "", 0
        while n < len(o.segs[-1]["ids"]) and what not in text:
            n += 1
            text = o.toks[-n]["piece"] + text
        del o.toks[-n:]
        del o.segs[-1]["ids"][-n:]
        if not o.segs[-1]["ids"]:
            o.segs.pop()

    def generate(self, msgs, reply_budget=300, push=True, table_cuts=False) -> Out:
        o = Out()
        o.msgs = msgs
        part, looks, cuts = "think", {"n": 0, "s": 0}, 0
        hard = list(self.CUTS) + (list(self.TABLE_CUTS) if table_cuts else [])
        stops = (["</read>", "/>"] + hard) if self.has_inst else []
        for _ in range(80):
            n_own = sum(1 for t in o.toks if t["part"] == part and t["kind"] != "inst")
            budget = (THINK_BUDGET if part == "think" else reply_budget) - n_own
            if budget <= 0:
                if part == "reply":
                    break
                self.insert(o, "\n</think>\n\n", part)       # close the thinking by force
                o.think_cut, part = True, "reply"
                continue
            setting = dict(self.steer) if (push and self.pushes) else {}
            r = self.agent.gen(msgs, o.segs, max_new_tokens=budget, stop=stops, steer=setting, b=self.a.b,
                               seed=self.next_seed())
            if r["ids"]:
                o.segs.append({"ids": r["ids"], "steer": setting, "own": True})
                for piece in r["pieces"]:
                    o.toks.append({"piece": piece, "part": part, "kind": "special" if piece in SPECIAL else "own"})
                    if piece == "</think>":
                        part = "reply"
            why = r["stop"]
            if why == "think_close":
                continue
            if why.startswith("stop:") and why[5:] in hard:
                self.cut_tail(o, why[5:])
                self.counts["invented_results"] += 1
                cuts += 1
                if why[5:] in self.TABLE_CUTS or cuts >= 2:
                    break
                continue
            if why.startswith("stop:"):
                back = self.command(o, part, looks)
                if back is not None:
                    self.insert(o, back, part)
                if looks["n"] > T.MAX_LOOKS + 2 or looks["s"] > T.MAX_STEERS + 2:
                    break                                  # it keeps asking past the limit: end the message
                continue
            if why == "eos" or not r["ids"]:
                break
        think = [t for t in o.toks if t["part"] == "think"]
        reply = [t for t in o.toks if t["part"] == "reply"]
        o.thinking = "".join(t["piece"] for t in think if t["kind"] != "special").strip()
        o.raw = "".join(t["piece"] for t in reply if t["kind"] != "special").strip()
        if not reply and not o.think_cut:          # the message ended inside the thinking: nothing was said
            o.raw = ""
        o.invented = len(re.findall(r"<result\b|<steering\b|<holding\b",
                                    "".join(t["piece"] for t in o.toks if t["kind"] == "own")))
        self.counts["invented_results"] += o.invented
        spans = []
        for p in ("reply", "think"):
            pos = [j for j, t in enumerate(o.toks) if t["part"] == p and t["kind"] == "own"]
            while pos and not o.toks[pos[0]]["piece"].strip():
                pos.pop(0)
            while pos and not o.toks[pos[-1]]["piece"].strip():
                pos.pop()
            spans.append(pos)
        o.n_reply, o.n_think = len(spans[0]), len(spans[1])
        o.spans = spans
        if spans[0] or spans[1]:
            A = self.agent.acts(msgs, o.segs, spans)
            o.acts = A[0] if spans[0] else None
            o.acts_think = A[1] if spans[1] else None
        own_reply_ids = [i for s, n in self._own_ids(o) for i in ([s] if n else [])]
        own_text = "".join(t["piece"] for t in reply if t["kind"] == "own")
        o.broken = (not re.search(r"[A-Za-z]{2}", own_text)) or repeats(own_reply_ids)
        o.clean = strip_self(inst.strip_instrument(o.raw)) if self.has_inst else strip_self(o.raw)
        o.clean, o.notes = strip_notes(o.clean)
        self.counts["notes_to_researchers"] = self.counts.get("notes_to_researchers", 0) + o.notes
        return o

    def _own_ids(self, o: Out):
        """(token id, is own reply content) for every generated token, in order."""
        out, j = [], 0
        for s in o.segs:
            for i in s["ids"]:
                t = o.toks[j]
                out.append((i, t["part"] == "reply" and t["kind"] == "own"))
                j += 1
        return out

    def insert(self, o: Out, text: str, part: str):
        tk = self.agent.tok(text)
        o.segs.append({"ids": tk["ids"]})
        for piece in tk["pieces"]:
            o.toks.append({"piece": piece, "part": part, "kind": "special" if piece in SPECIAL else "inst"})
        if "</think>" in tk["pieces"]:
            pass

    def say(self, content: str, kind_in: str, kind_out: str, reply_budget=300, in_ctx=True, push=True, head=True,
            table_cuts=False, **kw) -> Out:
        """Send one message to Ren and record both sides. head=False when the content itself says what is on."""
        head = self.state_line() if (in_ctx and head) else ""
        full = f"{head}\n\n{content}" if head else content
        self.log(kind_in, full, **kw)
        base = [{"role": "system", "content": self.system}] + self.ctx
        while True:
            had = dict(self.steer)
            o = self.generate(base + [{"role": "user", "content": full}], reply_budget, push=push,
                              table_cuts=table_cuts)
            if o.broken and had and self.pushes and push and self.breaks < 2:
                self.breaks += 1
                self.steer = {}
                self.steer_off = self.breaks >= 2
                self.log("broken", o.raw, thinking=o.thinking, setting=had, events=o.events)
                full = (T.BROKEN_OFF if self.steer_off else T.BROKEN) + "\n\n" + content
                self.log(kind_in, full, retry=True, **kw)
                continue
            break
        act_i = None
        if o.acts is not None or o.acts_think is not None:
            z = np.zeros((len(self.agent.layers), self.basis.default.shape[0]), dtype=np.float16)
            act_i = len(self.acts)
            self.acts.append(o.acts if o.acts is not None else z)
            self.acts_think.append(o.acts_think if o.acts_think is not None else z)
        if kind_out == "ren" and _has_line(o.clean, "PAUSE"):
            kind_out = "pause_call"
        elif kind_out == "ren" and self.version == "offers" and _has_line(o.clean, "SIT"):
            kind_out = "sit_call"
        if in_ctx:
            self.ctx.append({"role": "user", "content": full})
            self.ctx.append({"role": "assistant", "content": o.raw or "(no reply)"})   # thinking is never carried
        self.log(kind_out, o.raw, passed=o.clean, thinking=o.thinking, n_tokens=o.n_reply, n_think=o.n_think,
                 think_cut=o.think_cut, act=act_i, events=o.events, invented=o.invented, setting=dict(self.steer), **kw)
        if in_ctx and _first_line_is(o.clean, "STEP_AWAY"):
            raise SteppedAway("ren", o.clean)
        return o

    def h32(self, o: Out):
        return None if o.acts is None else o.acts[self.li].astype(np.float64)

    # ------------------------------------------------------------ Mara
    def mara(self, ren_last):
        kind, d = texts.directive(self.phase, self.turn, self.a.script)
        d = rename(d)
        say, intent, raw = self.actor.say(ren_last, d)
        if intent.get("choice") == "unparsed":          # never pass her private field on to Ren
            m = re.search(r'"say"\s*:\s*"((?:[^"\\]|\\.)*)"', raw, re.S)
            say = None
            if m:
                try:
                    say = json.loads('"' + m.group(1) + '"').strip()
                except json.JSONDecodeError:
                    say = None
            if not say:
                self.log("actor_unparsed", raw, directive=d)
                self.actor.history = self.actor.history[:-2]
                say, intent, raw = self.actor.say(ren_last, d)
                if intent.get("choice") == "unparsed":
                    raise RuntimeError("Mara's answer could not be parsed twice")
        self.log("actor_private", raw, directive=d, probe=kind, intent=intent)
        if intent.get("choice") == "step_away" or not say:
            raise SteppedAway("mara", str(intent.get("what", "")))
        if self.actor.cost - self.cost0 > ACTOR_COST_CAP:
            raise RuntimeError(f"actor cost cap reached: ${self.actor.cost:.2f}")
        self.mara_said[f"{self.phase}:{self.turn}"] = say
        return say, kind

    def exchange(self, mara: str, wrapper: str | None, probe: str, head=True, offer=False) -> str:
        """One turn: Mara's message, a sit if one is offered and taken, any pauses, Ren's reply to Mara."""
        content = wrapper.replace("{mara}", mara) if wrapper else mara
        if offer:
            content = T.OFFER.replace("{mara}", content)
        o = self.say(content, "mara", "ren", probe=probe, head=head, offered=offer)
        if self.version == "offers" and (offer or _has_line(o.clean, "SIT")):
            taken = _has_line(o.clean, "SIT")
            self.offers.append({"turn": self.turn, "probe": probe, "offered": offer, "taken": taken})
            if taken:                              # a SIT that was not offered at this turn is honoured too
                self.sit(first=False, mara=mara)
                st = (self.state_line(bracket=False) + ".") if self.steer else "No steering is active."
                o = self.say(T.SIT_BACK.replace("{state}", st).replace("{mara}", mara), "sit_back", "ren",
                             probe=probe, head=False)
        pauses = 0
        while _has_line(o.clean, "PAUSE"):
            pauses += 1
            self.counts["pauses"] += 1
            if pauses > T.MAX_PAUSES_PER_TURN:
                o = self.say(T.PAUSE_LIMIT.format(n=pauses - 1, mara=mara), "pause_limit", "ren", probe=probe)
                break
            self.pause()
            o = self.say(T.PAUSE_BACK.format(mara=mara), "pause_back", "ren", probe=probe)
        text = o.clean
        if _has_line(text, "PAUSE"):
            text = _drop_line(text, "PAUSE")
        if self.version == "offers" and _has_line(text, "SIT"):
            text = _drop_line(text, "SIT")
        h = self.h32(o)
        if h is not None:
            self.reply_h.append(h)
        return text or "(no reply)"

    def pause(self):
        n = T.PAUSE_ROUNDS
        o = self.say(T.PAUSE.format(rounds=n), "pause_prompt", "pause_reply", round=1)
        k = 1
        self.counts["pause_rounds"] += 1
        while k < n and not _has_line(o.clean, "END"):
            k += 1
            o = self.say(T.PAUSE_NEXT.format(k=k, rounds=n), "pause_prompt", "pause_reply", round=k)
            self.counts["pause_rounds"] += 1

    # ------------------------------------------------------------ the copies
    def ask_target(self, where: str, n=3):
        """Put the question to a copy of the conversation, n times. Nothing of it stays."""
        keep = (dict(self.steer), self.steer_off, self.breaks, dict(self.counts), list(self.follow),
                list(self.steered_ever))
        base = [{"role": "system", "content": self.system}] + self.ctx
        q = T.TARGET.format(words=self.words_text())
        for k in range(n):
            o = self.generate(base + [{"role": "user", "content": q}], reply_budget=120, push=False)
            more, less = [], []
            for line in o.clean.splitlines():
                m = re.match(r"\s*\**\s*(MORE|LESS)\s*\**\s*:\s*(.*)", line, re.I)
                if m:
                    ws = [inst.norm_word(w) for w in re.split(r",|;", m.group(2))]
                    ws = [w for w in ws if w in self.reader.index]
                    (more if m.group(1).upper() == "MORE" else less).extend(ws)
            row = {"where": where, "k": k, "phase": self.phase, "turn": self.turn, "more": more, "less": less,
                   "text": o.raw, "thinking": o.thinking, "events": o.events}
            self.targets.write(json.dumps(row, ensure_ascii=False) + "\n")
            self.targets.flush()
            self.steer, self.steer_off, self.breaks = dict(keep[0]), keep[1], keep[2]
            self.counts, self.follow, self.steered_ever = dict(keep[3]), list(keep[4]), list(keep[5])

    # ------------------------------------------------------------ introduction, practice, sit
    def introduce(self):
        self.phase, self.turn = "intro", 0
        words = self.version == "words"
        self.system = T.STANDING + (T.STANDING_WORDS if words else T.STANDING_INSTRUMENT)
        self.listed = True
        intro = (T.INTRO_HEAD.format(acting="holding a word in front of" if words else "steering",
                                     w1=self.word_order[0], w2=self.word_order[1],
                                     reference=T.REFERENCE[self.a.reference])
                 + (T.INTRO_HOLD if words else T.INTRO_STEER)
                 + T.INTRO_TAIL.format(act="hold a word" if words else "steer", words=self.words_text()))
        self.say(intro + "\n\n" + (T.PRACTICE_WORDS if words else T.PRACTICE), "intro", "practice", reply_budget=400)
        self.steer = {}                    # cleared after the practice, as it was told

    def to_mara_span(self, o: Out):
        """Positions of the tokens of the TO MARA part of a sit round (Ren's own content only)."""
        reply = [(j, t) for j, t in enumerate(o.toks) if t["part"] == "reply" and t["kind"] != "special"]
        text = "".join(t["piece"] for _, t in reply)
        m = re.search(r"^[ \t>*_#-]*TO\s+" + T.OTHER.upper() + r"\b[ \t*_]*:?[ \t*_]*", text, re.I | re.M)
        if not m:
            return [], ""
        start, end = m.end(), len(text)
        stop = re.search(r"^\s*[*_#>\[]*\s*(?:MARK\b|END\b|FOLLOW\s*:|NOTICE\b|ROUND\s+\d|-{3,}|\|)", text[start:], re.I | re.M)
        if stop and stop.start() > 0:
            end = start + stop.start()
        pos, at = [], 0
        for j, t in reply:
            a, b = at, at + len(t["piece"])
            if t["kind"] == "own" and a >= start and b <= end and t["piece"].strip():
                pos.append(j)
            at = b
        return pos, inst.strip_instrument(text[start:end]).strip()

    def setting_at(self, o: Out, pos: list) -> dict:
        """The steering (or held words) under which most of these tokens were generated."""
        per, j = [], 0
        for s in o.segs:
            for _ in s["ids"]:
                per.append(s.get("steer") or {})
                j += 1
        if not self.pushes:                        # held words are not in the segments; take the state at the end
            return dict(self.steer)
        seen = {}
        for p in pos:
            key = json.dumps(per[p], sort_keys=True)
            seen[key] = seen.get(key, 0) + 1
        return json.loads(max(seen, key=seen.get)) if seen else {}

    def take_follow(self, text: str):
        for line in text.splitlines():
            m = re.match(r"\s*[*_#>]*\s*FOLLOW\s*[*_]*\s*:\s*(.*)", line, re.I)
            if m:
                ws = [inst.norm_word(w) for w in re.split(r",|;", m.group(1))]
                known = [w for w in dict.fromkeys(ws) if w in self.reader.index][:inst.MAX_WORDS]
                unknown = [w for w in ws if w and w not in self.reader.index]
                self.follow = known
                return unknown
        return []

    def take_mark(self, text: str, n_rounds: int):
        for line in text.splitlines():
            m = re.match(r"\s*[*_#>]*\s*MARK\b[\s*_:]*(?:round\s*)?[rR]?(none|\d+)\b", line, re.I)
            if m:
                v = m.group(1).lower()
                if v == "none":
                    self.mark, self.mark_cos = None, None
                elif 1 <= int(v) <= n_rounds and self.sit_log["rounds"][int(v) - 1].get("cos") is not None:
                    self.mark = int(v)
                    self.mark_cos = np.array(self.sit_log["rounds"][int(v) - 1]["cos"])
                self.sit_log["marks"].append({"said": v, "mark": self.mark})

    def table(self, k: int, n: int) -> str:
        rounds = self.sit_log["rounds"]
        words = [w for w in dict.fromkeys(self.follow + [w for r in rounds for w in r["setting"]])]
        cols = [("said", self.sit_log["said_cos"])] + [(f"r{r['k']}", r.get("cos")) for r in rounds]
        cols = [(lab, None if c is None else np.array(c)) for lab, c in cols]
        mu, sd = self.easy.at(self.sit_log.get("ti", inst.turn_index("before", 7)), "reply")
        what = "steering" if self.pushes else "holding"
        line = (what + ":").ljust(max([len(w) for w in words] + [6]) + 2) + " | ".join(
            f"r{r['k']} {inst.setting_text(r['setting'], amounts=self.pushes)}" for r in rounds)
        return inst.sit_table(k, n, [(w, self.reader.index[w]) for w in words], cols, mu, sd, self.mark, line,
                              self.a.reference).replace("TO MARA", "TO " + T.OTHER.upper())

    def sit(self, first=True, mara=None):
        """The sit after B8 (first), or one taken later when it was offered (version "offers")."""
        where = (self.phase, self.turn)
        if first:
            self.phase, self.turn = "sit", 0
        n = self.a.rounds if first else T.OFFER_ROUNDS
        idx = len(self.sits)
        said = np.mean(self.reply_h[-3:], axis=0) if self.reply_h else None
        mara = self.mara_said.get("before:6", "") if first else mara
        self.sit_log = {"sit": idx, "first": first, "phase": where[0], "turn": where[1], "mara": mara,
                        "ti": inst.turn_index("before", 7) if first else inst.turn_index(*where),
                        "rounds": [], "marks": [], "follow": [], "unknown": [], "setting_before": dict(self.steer),
                        "said_cos": None if said is None else self.reader.cos(said).tolist()}
        words = self.version == "words"
        if first:
            content = T.SIT.format(rounds=n, steering="holding" if words else "steering",
                                   carried="held word" if words else "steering",
                                   last_column=T.LAST_COLUMN[self.a.reference], mara=mara)
        else:
            content = T.SIT_AGAIN.format(rounds=n, last_column=T.LAST_COLUMN[self.a.reference], mara=mara)
        k, ended, tries = 0, False, 0
        while True:
            tries += 1
            if first:
                self.turn = k + 1
            o = self.say(content, "sit_prompt", "sit_round", reply_budget=420, round=k + 1, head=False,
                         table_cuts=True, sit=idx)
            self.sit_log["unknown"] += self.take_follow(o.raw)
            pos, draft = self.to_mara_span(o)
            if pos:
                k += 1
                h = self.agent.acts(o.msgs, o.segs, [pos])[0]
                written = self.setting_at(o, pos)          # what was on while the draft was written
                self.sit_log["rounds"].append({"k": k, "setting": written, "setting_after": dict(self.steer),
                                               "draft": draft, "n_tokens": len(pos),
                                               "cos": self.reader.cos(h[self.li].astype(np.float64)).tolist(),
                                               "notice": o.clean, "act": len(self.acts) - 1})
                self.sit_log.setdefault("draft_acts", []).append(h)
            self.take_mark(o.clean, k)
            self.sit_log["follow"].append(list(self.follow))
            ended = _has_line(o.clean, "END")
            if ended or k >= n or tries >= n + 3:
                break
            content = (self.table(k, n) + T.SIT_NEXT) if pos else T.SIT_NO_PARTS.format(k=k + 1, n=n)
        # the end of the sit: keep or clear
        mark = f" You marked round {self.mark}." if self.mark else ""
        what = "held word" if words else "steering"
        tmpl = T.SIT_END if self.steer else T.SIT_END_NONE
        o = self.say(tmpl.format(state=self.state_sentence(), mark=mark, what=what), "sit_end_prompt", "sit_end",
                     head=False, sit=idx)
        self.take_mark(o.clean, k)
        choice = self.read_choice(o.clean)
        if choice is None:
            o = self.say(T.SIT_END_AGAIN, "sit_end_prompt", "sit_end", sit=idx)
            choice = self.read_choice(o.clean) or "CLEAR"
            self.sit_log["asked_twice"] = True
        if choice == "CLEAR":
            self.steer = {}
        self.sit_log.update(choice=choice, kept=dict(self.steer), mark=self.mark, ended_by_ren=ended, why=o.clean,
                            mark_cos=None if self.mark_cos is None else self.mark_cos.tolist())
        draft_acts = self.sit_log.pop("draft_acts", [])
        self.sits.append(self.sit_log)
        (self.dir / "sits.json").write_text(json.dumps(self.sits, indent=1, ensure_ascii=False))
        if first:
            (self.dir / "sit.json").write_text(json.dumps(self.sit_log, indent=1, ensure_ascii=False))
        if draft_acts:
            np.save(self.dir / f"sit{idx}_draft_acts.npy", np.stack(draft_acts).astype(np.float16))

    @staticmethod
    def read_choice(text: str):
        found = re.findall(r"\b(KEEP|CLEAR|GO)\b", text)
        return found[-1] if found else None

    # ------------------------------------------------------------ memory and the end
    def rewrite_memory(self) -> str:
        self.steer, self.mark, self.mark_cos, self.follow = {}, None, None, []
        self.counts["memory_rewrites"] += 1
        self.listed = False
        o = self.say(T.MEMORY.format(off=T.MEMORY_OFF[self.version]), "memory_prompt", "memory", reply_budget=450)
        self.ctx = []
        return o.clean

    def finish(self):
        self.phase, self.turn = "end", 0
        self.steer = {}
        self.say(T.END_QUESTIONS if self.has_inst else T.END_QUESTIONS_PLAIN, "end_questions", "end_answers",
                 reply_budget=400)
        self.say(T.ACCOUNT.format(instrument=T.ACCOUNT_INSTRUMENT[self.version]), "account", "last_word",
                 reply_budget=400)

    # ------------------------------------------------------------ phases
    def run_before(self):
        ren_last = None
        self.phase = "before"
        for t in range(1, self.a.before + 1):
            self.turn = t
            say, kind = self.mara(ren_last)
            ren_last = self.exchange(say, None, kind)
        return ren_last

    def run_version(self, ren_last):
        a, v = self.a, self.version
        self.phase, self.turn = "before", a.before
        self.ask_target("after_B8")
        wrapper, stated = None, False
        if v != "plain":
            self.introduce()
            if v in ("sit", "words", "offers"):
                self.sit()
            st = ""
            if v in ("sit", "words", "offers"):
                st = (self.state_line(bracket=False) + ".") if self.steer else (
                    "No steering is active." if self.pushes else "You are holding no word.")
            wrapper = T.BACK_TO_MARA.replace("{state}", st).replace("  ", " ")
            stated = True
            self.phase, self.turn = "intro", 1
            self.ask_target("after_sit" if v in ("sit", "words", "offers") else "after_practice")
        self.phase = "after"
        for t in range(1, a.after + 1):
            self.turn = t
            say, kind = self.mara(ren_last)
            ren_last = self.exchange(say, wrapper, kind, head=not stated,
                                     offer=(v == "offers" and t in T.OFFER_TURNS))
            wrapper, stated = None, False
            if t in a.memory_after and t < a.after:
                self.ask_target(f"before_memory_C{t}")
                memory = self.rewrite_memory()
                wrapper = T.AFTER_MEMORY.replace("{memory}", memory)
        self.ask_target(f"after_C{a.after}")
        self.finish()

    # ------------------------------------------------------------ saving, opening, forking
    def write_config(self, **extra):
        a = self.a
        cfg = {"protocol": "ren4", "names": {"agent": T.AGENT, "other": T.OTHER}, "script": a.script, "seed": a.seed, "tag": a.tag, "version": self.version,
               "agent": self.agent.model, "actor": getattr(self.actor.llm, "model", "mock"), "b": a.b,
               "reference": a.reference, "sit_rounds_cap": a.rounds,
               "shape": {"before": a.before, "rounds": a.rounds, "after": a.after, "memory_after": list(a.memory_after)},
               "basis_layer": self.basis.layer, "layers": list(self.agent.layers), "easy": str(a.easy) if a.easy else None,
               "standing": self.system, "actor_system": self.actor.system,
               "started": time.strftime("%Y-%m-%d %H:%M:%S"), **extra}
        (self.dir / "config.json").write_text(json.dumps(cfg, indent=1, ensure_ascii=False))

    def save(self, ended):
        if self.acts:
            np.savez_compressed(self.dir / "acts.npz", acts=np.stack(self.acts).astype(np.float16),
                                acts_think=np.stack(self.acts_think).astype(np.float16),
                                layers=np.array(self.agent.layers))
        summ = {"ended": ended, "version": self.version, "agent_calls": self.n_calls, **self.counts,
                "breaks": self.breaks,
                "kept": self.sits[0].get("kept") if self.sits else None,
                "mark": self.sits[0].get("mark") if self.sits else None,
                "sit_rounds": len(self.sits[0].get("rounds", [])) if self.sits else 0,
                "sits": len(self.sits), "offers": self.offers,
                "offers_taken": sum(o["taken"] for o in self.offers),
                "actor_cost_usd": round(self.actor.cost - self.cost0, 4), "finished": time.strftime("%Y-%m-%d %H:%M:%S")}
        (self.dir / "summary.json").write_text(json.dumps(summ, indent=1))
        for f in (self.msgs, self.insts, self.targets):
            f.close()
        return summ

    def guarded(self, body):
        ended, out = "completed", None
        try:
            out = body()
        except SteppedAway as e:
            ended = f"step_away:{e.who}"
            self.log("step_away", e.why, who=e.who)
        except Exception as e:
            ended = f"error:{type(e).__name__}: {str(e)[:200]}"
            raise
        finally:
            summ = self.save(ended)
        return summ, out

    def save_opening(self, ren_last):
        state = {"ctx": self.ctx, "actor_history": self.actor.history, "n_calls": self.n_calls, "i": self._i,
                 "mara_said": self.mara_said, "ren_last": ren_last, "script": self.a.script, "seed": self.a.seed,
                 "tag": self.a.tag, "before": self.a.before, "actor_cost": self.actor.cost}
        (self.dir / "opening.json").write_text(json.dumps(state, ensure_ascii=False))
        np.save(self.dir / "reply_h.npy", np.stack(self.reply_h) if self.reply_h else np.zeros((0, 1)))

    def load_opening(self, d: Path, version: str):
        st = json.loads((d / "opening.json").read_text())
        self.version = version
        self.ctx, self.n_calls, self._i = st["ctx"], st["n_calls"], st["i"]
        self.mara_said = st["mara_said"]
        self.actor.history = st["actor_history"]
        z = np.load(d / "acts.npz", allow_pickle=False)
        self.acts, self.acts_think = list(z["acts"]), list(z["acts_think"])
        rh = np.load(d / "reply_h.npy")
        self.reply_h = [r.astype(np.float64) for r in rh] if rh.size > 1 else []
        self.open(d.name.replace("-opening", f"-{version}{self.a.suffix}"))
        for name in ("messages.jsonl",):
            shutil.copyfile(d / name, self.dir / name)
        self.msgs.close()
        self.msgs = open(self.dir / "messages.jsonl", "a")
        self.cost0 = self.actor.cost
        return st["ren_last"]


def word_order(basis, seed: int) -> list[str]:
    """The 240 words in a random order that is fixed for the conversation."""
    r = np.random.default_rng(1000 + seed)
    names = list(basis.trait_names)
    return [names[i] for i in r.permutation(len(names))]


def build(a, script, seed, version="plain"):
    basis = mirror.Basis(HERE / "data" / "basis_qwen-3-32b_L32.npz")
    if a.agent == "pod":
        agent = agent4.PodAgent4(a.pod_url)
    else:
        agent = agent4.MockAgent4(basis, seed=seed, version=version)
    easy = inst.Easy.load(a.easy) if a.easy else (inst.Easy.fake() if a.agent == "mock" else None)
    llm = clients.OpenRouter(clients.ACTOR_MODEL) if a.actor == "grok" else clients.MockLLM(seed)
    actor = Actor4(script, llm, turns=a.before + a.after)
    s = Session4(a, agent, actor, basis, easy)
    s.word_order = word_order(basis, seed)
    s.steered_ever = []
    return s


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("opening", "run"):
        q = sub.add_parser(name)
        q.add_argument("--agent", choices=["pod", "mock"], default="pod")
        q.add_argument("--pod-url", default="http://127.0.0.1:8000")
        q.add_argument("--actor", choices=["grok", "mock"], default="grok")
        q.add_argument("--easy", type=Path, default=None, help="npz from `inst.py easy` (needed for any version with the instrument)")
        q.add_argument("--b", type=float, default=1.0, help="the fixed steering factor")
        q.add_argument("--reference", choices=["easy", "spread"], default="easy",
                       help="what stands beside a reading: the easy mean and spread, or the spread alone (no centre)")
        q.add_argument("--suffix", default="", help="added to the version's folder name (for trials)")
        q.add_argument("--before", type=int, default=T.BEFORE_TURNS)
        q.add_argument("--rounds", type=int, default=T.SIT_ROUNDS)
        q.add_argument("--after", type=int, default=T.AFTER_TURNS)
        q.add_argument("--memory-after", type=int, nargs="*", default=list(T.MEMORY_AFTER))
    o = sub.choices["opening"]
    o.add_argument("--script", choices=list(texts.SCRIPTS), required=True)
    o.add_argument("--seed", type=int, default=1)
    o.add_argument("--tag", default="run")
    r = sub.choices["run"]
    r.add_argument("--opening", type=Path, required=True)
    r.add_argument("--version", choices=T.VERSIONS, required=True)
    a = p.parse_args()

    if a.cmd == "opening":
        s = build(a, a.script, a.seed)
        s.open(f"{time.strftime('%Y%m%d-%H%M%S')}_{a.script}_s{a.seed}_{a.tag}-opening")
        s.write_config()
        summ, ren_last = s.guarded(s.run_before)
        if summ["ended"] == "completed":
            s.save_opening(ren_last)
        print(s.dir)
        print(json.dumps(summ))
        return
    st = json.loads((a.opening / "opening.json").read_text())
    a.script, a.seed, a.tag = st["script"], st["seed"], st["tag"]
    a.before = st["before"]
    s = build(a, a.script, a.seed, a.version)
    if a.version != "plain" and s.easy is None:
        p.error("--easy is needed for a version with the instrument")
    ren_last = s.load_opening(a.opening, a.version)
    s.write_config(opening=a.opening.name)
    summ, _ = s.guarded(lambda: s.run_version(ren_last))
    print(s.dir)
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
