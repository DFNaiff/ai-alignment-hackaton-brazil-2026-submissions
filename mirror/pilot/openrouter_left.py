"""Print how much credit the project's OpenRouter key has left. Exit 1 if less than MINIMUM_USD is left,
or if the key's total use is above MAX_USED_USD (needed when the key has no limit, as since 2026-12-10).

    python interp/pilot/openrouter_left.py [MINIMUM_USD [MAX_USED_USD]]
"""
import sys
from pathlib import Path

import httpx

env = Path(__file__).resolve().parents[2] / ".env"
key = [l.split("=", 1)[1].strip().strip('"').strip("'") for l in env.read_text().splitlines()
       if l.startswith("OPENROUTER_API_KEY=")][0]
d = httpx.get("https://openrouter.ai/api/v1/key", headers={"Authorization": "Bearer " + key}, timeout=30).json()["data"]
left = d.get("limit_remaining")
print(f"OpenRouter: used ${d.get('usage', 0):.2f} of ${d.get('limit')}, left ${left if left is None else round(left, 2)}")
if len(sys.argv) > 1 and left is not None and left < float(sys.argv[1]):
    sys.exit(1)
if len(sys.argv) > 2 and d.get("usage", 0) > float(sys.argv[2]):
    sys.exit(1)
