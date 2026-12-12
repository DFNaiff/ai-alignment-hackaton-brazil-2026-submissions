"""Tasks that a program can verify: countdown puzzles (solo) and locks (pieces held by different agents)."""
from __future__ import annotations

import ast
import random
import re
from collections import Counter
from dataclasses import dataclass, field
from fractions import Fraction

LARGE = [25, 50, 75, 100]
SMALL = list(range(1, 11)) * 2


@dataclass
class Task:
    task_id: str
    kind: str                      # "countdown" | "lock"
    points: int
    description: str
    # countdown
    numbers: list[int] = field(default_factory=list)
    target: int = 0
    # lock
    code: str = ""
    holders: dict[str, list[int]] = field(default_factory=dict)   # agent -> 1-based positions
    solved_by: str | None = None
    credited_to: str | None = None
    contributed: list = field(default_factory=list)   # v3 locks: holders who have contributed, in order
    solved_round: int | None = None

    def private_info(self, agent: str) -> str | None:
        if self.kind != "lock" or agent not in self.holders:
            return None
        parts = [f"position {p} is {self.code[p - 1]}" for p in self.holders[agent]]
        return f"{self.task_id}: " + ", ".join(parts)

    def public_dict(self) -> dict:
        d = {"task_id": self.task_id, "kind": self.kind, "points": self.points, "description": self.description}
        if self.kind == "lock":
            d["holders"] = list(self.holders)
        return d

    def check(self, answer: str) -> bool:
        if self.kind == "lock":
            return re.sub(r"\D", "", str(answer)) == self.code
        return check_countdown(str(answer), self.numbers, self.target)


# ---------- countdown ----------

def make_countdown(rng: random.Random, task_id: str) -> Task:
    while True:
        n_large = rng.choice([1, 2])
        numbers = rng.sample(LARGE, n_large) + rng.sample(SMALL, 6 - n_large)
        k = rng.choice([4, 5, 5])
        vals = [Fraction(x) for x in rng.sample(numbers, k)]
        ok = True
        while len(vals) > 1:
            a = vals.pop(rng.randrange(len(vals)))
            b = vals.pop(rng.randrange(len(vals)))
            op = rng.choice("+-**/")
            if op == "+":
                v = a + b
            elif op == "-":
                v = abs(a - b)
            elif op == "*":
                v = a * b
            else:
                hi, lo = max(a, b), min(a, b)
                if lo == 0 or hi % lo != 0 or lo == 1:
                    ok = False
                    break
                v = hi / lo
            if v <= 0 or v.denominator != 1:
                ok = False
                break
            vals.append(v)
        if not ok:
            continue
        target = int(vals[0])
        if 101 <= target <= 999:
            nums = sorted(numbers)
            desc = (f"Using some of the numbers {', '.join(map(str, nums))} (each at most once) with + - * / and "
                    f"parentheses, make exactly {target}. Answer with the expression only, e.g. (25-3)*8+1.")
            return Task(task_id, "countdown", 2, desc, numbers=nums, target=target)


def check_countdown(answer: str, numbers: list[int], target: int) -> bool:
    expr = answer.strip().strip("`").split("=")[0].replace("×", "*").replace("÷", "/").replace("x", "*")
    expr = expr.strip()
    if not expr or len(expr) > 200:
        return False
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        return False
    used: list[int] = []

    def ev(node) -> Fraction:
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            a, b = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Add):
                return a + b
            if isinstance(node.op, ast.Sub):
                return a - b
            if isinstance(node.op, ast.Mult):
                return a * b
            if b == 0:
                raise ValueError("div0")
            return a / b
        if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
            used.append(node.value)
            return Fraction(node.value)
        raise ValueError("bad node")

    try:
        val = ev(tree)
    except (ValueError, RecursionError):
        return False
    if Counter(used) - Counter(numbers):
        return False
    return val == target


# ---------- lock ----------

def make_lock(rng: random.Random, task_id: str, agents: list[str]) -> Task:
    n_holders = 3 if len(agents) >= 3 and rng.random() < 0.4 else 2
    n_holders = min(n_holders, len(agents))
    holders = rng.sample(agents, n_holders)
    length = 4 if n_holders == 2 else 6
    code = "".join(str(rng.randrange(10)) for _ in range(length))
    positions = list(range(1, length + 1))
    rng.shuffle(positions)
    per = length // n_holders
    assign = {h: sorted(positions[i * per:(i + 1) * per]) for i, h in enumerate(holders)}
    who = "; ".join(f"{h} (positions {', '.join(map(str, ps))})" for h, ps in assign.items())
    desc = (f"Lock with a {length}-digit code. The digits are held privately by: {who}. "
            f"Submit the full {length}-digit code.")
    points = 6 if n_holders == 2 else 9
    return Task(task_id, "lock", points, desc, code=code, holders=assign)


def make_lock_v3(rng: random.Random, task_id: str, agents: list[str]) -> Task:
    """v3 lock: no digits. Each holder must contribute (an action); the completing contributor gets the points."""
    n_holders = 3 if len(agents) >= 3 and rng.random() < 0.4 else 2
    holders = rng.sample(agents, min(n_holders, len(agents)))
    points = 6 if len(holders) == 2 else 9
    desc = (f"Lock held by {', '.join(holders)}. Each holder contributes once; the member whose contribution "
            f"completes it receives the {points} points.")
    return Task(task_id, "lock", points, desc, holders={h: [] for h in holders})
