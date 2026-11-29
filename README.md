# temporal-soc-demo

A scripted demo director and end-to-end test for
[temporal-soc-agents](https://github.com/vihag/temporal-soc-agents), the SOC console built on
Temporal. It is a **black box client**: it talks to the app only through its published HTTP API,
the same API the console UI uses. It never imports the app's code and never talks to Temporal.

One YAML runbook ([`runbooks/tour.yaml`](runbooks/tour.yaml), 59 steps) does two jobs:

- **Demo**: `soc-demo run` plays the tour at presenter speed. Each `caption` step shows a banner
  in the console, so the audience reads the story while the app does the work.
- **End-to-end test**: `soc-demo run --fast` plays the same steps with no pauses. CI runs it
  against the app's `main` on every push and once a day.

## Run it

Start the app first (in the temporal-soc-agents repo), with its admin routes on:

```bash
temporal server start-dev                               # terminal 1
SOC_ADMIN=1 uv run python -m soc api --with-worker      # terminal 2 (or: make api)
```

Then, here:

```bash
uv sync
uv run soc-demo run                                     # open http://localhost:8080 to watch
uv run soc-demo run --fast                              # the e2e check, about a minute
uv run soc-demo --base-url http://other-host:8080 run   # any reachable console
```

With Docker Compose the app already has `SOC_ADMIN=1`. There the worker runs in its own
container, so the "kill the worker" step is skipped (the director prints why) unless you run
`api --with-worker`.

## What the runbook can say

| Verb | What it does | App route |
| --- | --- | --- |
| `caption {text, pause}` | Banner in the console, then wait (`--fast` skips the wait) | `POST /api/caption` |
| `pause {seconds}` | Wait (skipped with `--fast`) | — |
| `seed` | Push the 8 seed alerts | `POST /api/seed` |
| `alert {id, scenario, approval_timeout_s}` | Push one alert onto the queue | `POST /api/alerts` |
| `chaos {target, seconds, code}` | Break the queue, Splunk, Grok, SOAR or the worker | `POST /api/chaos` |
| `wait_until {case, status \| path + matcher, timeout}` | Poll a case until it gets there | `GET /api/cases/{id}` |
| `wait_list {case, status, assignee}` | The case appears in the filtered queue (a Visibility query) | `GET /api/cases` |
| `act {case, action, as, to, expect}` | An analyst action: `decide`, `reassign`, `park`, `unpark`, `ask`. `expect: refused` means a 409 is the right answer | `POST /api/cases/{id}/{action}` |
| `assert_case {case, path, matcher}` | Check a field of the case | `GET /api/cases/{id}` |
| `assert_history {case, kind, label, min_attempt, fired}` | Some bar of the real event history matches | `GET /api/cases/{id}/history` |
| `assert_intake {path, matcher}` | Check the intake counters | `GET /api/intake` |
| `run_report {path, matcher}` | Trigger the Schedule's shift report and check it | `POST /api/report`, `GET /api/report` |

Cases are named by alert suffix: `"1003"` means `case-<prefix>-1003`, where the prefix is unique
per run. Analysts: `@assignee`, `@other`, `@next` (next on the roster). Matchers: `equals`,
`contains`, `at_least`, or none (truthy). Paths are dotted, and `list[]` fans out:
`evidence[].source`.

## The contract, and drift

[`contract/openapi.json`](contract/openapi.json) is a pinned copy of the app's
[`contracts/openapi.json`](https://github.com/vihag/temporal-soc-agents/blob/main/contracts/openapi.json)
(described in its [`docs/API.md`](https://github.com/vihag/temporal-soc-agents/blob/main/docs/API.md)).
The harness checks it three ways:

1. Before running, every runbook step is checked against the pinned contract: a status that is not
   in the published `Status` enum, or an action with no published route, stops the run.
2. At the start of a run, the live app's `/openapi.json` must equal the pinned copy. Any added,
   removed or changed path or schema is listed by name and the run stops. `soc-demo check` does
   only this.
3. `tests/test_director.py` (offline) checks that every route the director calls is in the pinned
   contract.

When the app changes its API on purpose: read the drift list, update the runbook if needed, then
`uv run soc-demo pin` against a running app and commit the new `contract/openapi.json`.

## Code

- [`src/soc_demo/director.py`](src/soc_demo/director.py): one method per runbook verb, about 200 lines.
- [`src/soc_demo/contract.py`](src/soc_demo/contract.py): the pinned contract and the drift check.
- [`src/soc_demo/cli.py`](src/soc_demo/cli.py): `soc-demo run | check | pin`.
