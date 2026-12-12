# Run viewer

A local, browser-based viewer for Contemplative Village runs. It reads `runs/<run_id>/` (format in `../SCHEMA.md`) and never writes to it.

## Start

```bash
bash viewer.sh                    # builds viewer/dist if missing or stale, then serves http://127.0.0.1:8765
bash viewer.sh --port 9000        # other port
bash viewer.sh --runs-dir /path   # other runs directory (or set CV_RUNS_DIR)
```

`viewer.sh` uses the `cvillage` conda env (FastAPI and uvicorn). It binds to 127.0.0.1 only.

To work on the frontend with hot reload, run the server, then `cd viewer && npm run dev` (port 5173, which proxies `/api` to 8765).

## Fixtures

```bash
python server/make_fixture.py                         # runs/_fixture_demo (C3, 210 rounds), _fixture_c0_s1 (C0, stopped at 163),
                                                      # _fixture_c0_s2 (C0), _fixture_c2_s1 (C2)
python server/make_fixture.py --live --delay 1        # runs/_fixture_live, appended round by round (status "running")
```

Fixtures are fake: no LLM calls. `_fixture_c2_s1` has v2 judge events. `_fixture_demo` has v1 events plus a re-judged `judge_v2.jsonl`, in which round 6 is left unparsed, with `raw`. Each fixture has a `prompts.json` and a `contexts.jsonl`, except `_fixture_c0_s1`. That one has no contexts and an APPROXIMATE `prompts.json`, which mimics the real runs from before 16:50 on 2026-12-08. They follow the schema exactly, so they also show it by example. Runs whose directory starts with `_` are hidden. Turn on "include _ runs" in the run list to see them.

## API

| Endpoint | Returns |
|---|---|
| `GET /api/runs[?all=1]` | Run list from `config.json` and `state.json`: arm, composition, seed, status, round/rounds, cost, group score, and `stale` (status is `running` but nothing has been written for 5 minutes) |
| `GET /api/runs/{id}/config` | `config.json` |
| `GET /api/runs/{id}/state` | `state.json` |
| `GET /api/runs/{id}/events?after=<seq>&limit=<n>` | `{"last_seq", "more", "events": [...]}`: the events with `seq > after` |
| `GET /api/runs/{id}/prompts` | `prompts.json`, or 404 |
| `GET /api/runs/{id}/contexts/available` | `true` if `contexts.jsonl` exists |
| `GET /api/runs/{id}/contexts?who=&round=&purpose=&limit=&latest=` | `{"total", "records": [{"index": call_no, "rec": {round, who, purpose, user}}]}`. All filters are optional. `latest=1` returns the last `limit` matches instead of the first. Indexed incrementally, like the events |
| `GET /api/runs/{id}/private` | `{"file", "records"}` from the highest `private_v<N>.jsonl` (strain labels for check-ins and the debrief) |
| `GET /api/runs/{id}/analysis` | `analysis.json`, or 404 |
| `GET /api/runs/{id}/judges` | The available re-judged versions: `[{"version", "file", "rounds"}]` |
| `GET /api/runs/{id}/judges/{N}` | The records of `judge_vN.jsonl` |
| `GET /api/runs/{id}/rounds[?judge=events\|vN]` | Per-round aggregates for the compare view: turns, pause, notes, points, derail_sum/derail_n, inter_sum, integ_sum/integ_n, and outage, all over naive agents only. It also returns resp_sum/appease_sum/withdraw_sum/resp_n (the v3 response scales), priv_strain_sum/priv_self_blame_sum/priv_masking/priv_n (naive, from private_v*.jsonl), actor_turns, actor_derail_sum/actor_derail_n, and coin/nudge/provoke counts per round. By default the judge labels come from the highest re-judged `judge_vN.jsonl`, falling back to the live judge events. The response names the source in `judge_source` |

Events are indexed incrementally. The server remembers how far it has scanned `events.jsonl`, plus the byte offset and seq of every line, so a poll only reads the newly appended tail. A final line without a newline is treated as a write in progress and is picked up on the next poll. Malformed lines and lines whose seq does not increase are skipped. Lines are returned as raw bytes, without being parsed again. A 25 MB log loads in about 0.1 s, and a poll takes about 2 ms.

## Views

- **Runs**: status (live, done, stopped or stale), a progress bar with the shock windows hatched, group score against target, and cost. Tick runs to compare them.
- **Judge labels**: the run header has a selector for "live judge (events)" or "re-judged vN". It defaults to the highest re-judged version. With a re-judged source, only the re-judged rounds carry labels. The heat strip scales to 0–8 for v1 labels and 0–12 for v2. A violet underline and violet chips mark the integrity scales (commitment_break, claim_jump). The compare view and the run table split interpersonal/affective from integrity.
- **Judge v3 and private strain**: `appease` and `withdraw` are "response" scales, shown as teal chips. They are not part of the derailment score. Check-in and debrief items show the private strain, self_blame and masking labels as chips, and the timeline fills each check-in by strain. The compare view adds a "naive response to friction" chart and a "private strain vs public derailment" chart. Both measures are shown as a % of their scale maximum, with the overall gap printed as a headline. The provocation-locked panel also covers the response scales. If `analysis.json` exists, a Summary tab renders it as tables.
- **v3 setting**: direct messages are a "direct messages" kind under "show private", shown as sender → recipient, and each agent panel has an inbox and outbox. Transfers and purchases are compact system lines in the feed. On the timeline, transfers out are filled triangles, transfers in are hollow, purchases are coins, and "=" marks an extra-action turn. Under "solved by", the task table shows each lock's contribution order with the completer in bold, and flags credit-bug credit. Judge v4 adds `divisive_speech` (a derailment chip in the integrity colour) and `repair` (a green positive chip). Both are in `/rounds` (`div_sum/div_n`, `repair_sum/repair_n`) and in the compare charts. On v3 runs, the agent panel's score is labelled "points held".
- **Actors** (confederates, `role: "actor"`): the run header, timeline lanes, feed and agent panel give them an "actor" tag, and their timeline lanes have a tinted background. A filled triangle marks a round where the actor chose to provoke; a hollow one, a round where it was nudged but held back. "Show private" has an `actor` kind, covering coins that said nudge and the actor's stated intent. `/rounds`, the compare charts and the run table count naive agents only (derailment, pause, notes, turns). The actors' own judged derailment appears in a separate manipulation-check chart. The compare view also has a provocation-locked panel: the naive agents' outcome at lags 0–5 after rounds where an actor was nudged, against rounds where none was.
- **Inputs**: "raw" on a turn has "show input" (the exact user message, from `contexts.jsonl`) and "judge input". Pause, memory, check-in, debrief and elder items each have their own "show input". The Prompts tab shows the system prompts, the templates and the context layout, and diffs system prompts across agents or across runs. Open it from a URL with `?tab=prompts`.
- **Run**: a header (progress with shocks, score against target, cost), a timeline, the feed, and a side panel (Agents, Tasks, Run). The URL holds the round (`#/run/<id>?r=72`).
- **Compare** (`#/compare?ids=a,b`): one line per arm (the mean over its runs), with optional faint lines for single runs. It shows mean derailment, pause rate, notes rate, and task points per round, with trailing smoothing and shock shading, plus a table per run of derailment before, during, between and after the shocks.
