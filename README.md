# DockClock

**A detention-fee audit agent for an Incheon cold-chain night dock — traced with [Sentry Agent Tracing](https://docs.sentry.io/concepts/key-terms/agent-tracing/).**

DockClock reconciles a US drayage carrier's invoice (Pacific time) against the Korean night crew's gate
note (KST), the terminal tariff and the carrier's container-event feed, then either approves the invoice or
drafts a dispute.

This repository is the entry for the **Sentry Agent Tracing Challenge**: the same three invoices were
audited by two releases, both traced for real with Sentry Agent Tracing:

- Write-up: **https://dev.to/gongback-lab/sentry-showed-zero-tool-errors-my-audit-agent-approved-a-1835-overcharge-3gnl**
- Live trace replay: **https://gongback-lab.github.io/dockclock/**
- Sentry project: `gongback-lab / dockclock` (free Developer plan)

| | release | verdict on the invoices |
|---|---|---|
| Before | `before-1.0.0` (tag `before-1.0.0`, commit `779881d`) | **0 / 3 invoices correct** — approved a $1,835 overcharge and disputed a clean invoice. Every tool span was green. |
| After | `after-2.0.0` (tag `after-2.0.0`, commit `46f76ef`) | **3 / 3 invoices, 7 / 7 lines correct** |

- Live trace replay: **https://gongback-lab.github.io/dockclock/**
- Sentry project: `gongback-lab / dockclock` (free Developer plan)

---

## 1. The invoice that reconciled in every dashboard

`INV-LAX-88213` (Pacific Drayage LLC) asks for **$2,162.50** for one 40' reefer container:

| # | code | line | billed |
|---|---|---|---|
| 1 | DET | Detention — 18.5 hrs @ $95.00 | $1,757.50 |
| 2 | CHS | Chassis split — 2 × $65.00 | $130.00 |
| 3 | PRE | Pre-pull — 1 × $275.00 | $275.00 |

What the records actually support: **$327.50** — so **$1,835.00 of the invoice is wrong**. The carrier's
portal memo says it: *"Driver-app gate-out recorded 2026-12-25 00:10 (device local time, no UTC offset
attached)."* The Incheon gate note says the truck left at `12/25(금) 00:10 KST` — which is
`2026-12-24 07:10 PST`, not `2026-12-25 00:10 PST`.

`before-1.0.0` **approved the $2,162.50 in full**, in 18 model calls and 111,250 tokens, with **zero tool
errors**. The trace is below — every tool span is green.

---

## 2. What the traces showed (the four silent failures)

| # | Finding | Evidence in the `before-1.0.0` trace | Fix in `after-2.0.0` |
|---|---|---|---|
| 1 | **Timezone relabel instead of conversion** — `to_pacific()` stamped the Pacific zone on the KST wall clock | `execute_tool convert_to_pacific` input `2026-12-25 00:10` → result `pacific_time: 2026-12-25T00:10:00-08:00` (17 h late). `compute_detention` then returned 18.5 h / $1,757.50 — exactly what the carrier billed. | attach `Asia/Seoul`, then `.astimezone(America/Los_Angeles)` → `2026-12-24T07:10:00-08:00` → 70 min overrun → 1.5 h → **$142.50** |
| 2 | **A 503 swallowed into an empty list** — `get_container_events` caught the portal outage and returned `{"ok": true, "count": 0, "events": []}` | the tool span is `ok`, 66 B, result `{"ok": true, "count": 0, "events": []}`; the model concluded "no waiver event" and allowed the $130 chassis split | `PortalUnavailable` (retryable) propagates → the span turns **red**, the harness retries once (`0 B · 0.03 ms error` → `1.17 kB · 2.61 ms ok`), and the waiver `EV-8842` is found → **$0.00** |
| 3 | **Tariff cache keyed by charge code only** — a look-up for `LGB-LBCT / PRE` returned the cached `LAX-WILM / PRE` record | `execute_tool get_tariff` called with `terminal: "LGB-LBCT", charge_code: "PRE"` returned `terminal: "LAX-WILM", rate_usd: 275` in 0.03 ms (cache hit; 293 B, 0.15 ms on the LAX-WILM miss); the model approved $275 instead of the correct $185 | cache key `(terminal, charge_code)` → `LGB-LBCT → $185` → **$185.00** |
| 4 | **Token bloat** — 18 verbose catalogue tools on every call, a 143-event feed returned verbatim, a ~460-word prompt | 4,303 tokens of tool definitions × 18 model calls ≈ **77k of the trace's 111k tokens (69%)**; the 143-event feed is 55 kB (~14k tokens) per copy | staged exposure: **3** tools on intake (~216 tok), **10** on working calls (~1,031 tok), **2** on the closing call (~127 tok); charge-relevant projection of the feed (5 rows of 143); 300-word prompt |

The story the dashboard missed: in `before-1.0.0` the only red spans were two transient model-API 503s
that the retry wrapper absorbed — **0 tool errors out of 35 tool calls**. In `after-2.0.0` the tool error
count goes *up* (1), because the portal's 503 finally surfaces as a span the agent can act on.

A second, quieter finding: the same timezone bug is not biased toward the carrier. On the **clean control
invoice** `INV-LAX-88240` (correctly billed $280.00) the before agent computed 18.0 h from a `22:40 KST`
gate-out and *disputed a valid $95 detention line for $1,615*.

---

## 3. Before / After

### Correctness (graded against `tests/truth.json`)

| Invoice | Records support | before-1.0.0 | after-2.0.0 |
|---|---|---|---|
| `INV-LAX-88213` | allowed $327.50 · dispute $1,835.00 | approve $2,162.50 ✗ (0/3 lines) | dispute $1,835.00 — allowed $327.50 ✓ (3/3) |
| `INV-LAX-88240` (clean control) | approve $280.00 | dispute $1,615.00 ✗ (1/2 lines) | approve $280.00 ✓ (2/2) |
| `INV-LGB-88311` | allowed $280.00 · dispute $1,657.50 | approve $1,937.50 ✗ (0/2 lines) | dispute $1,657.50 — allowed $280.00 ✓ (2/2) |
| **Total** | | **0/3 invoices · 1/7 lines** | **3/3 invoices · 7/7 lines** |

### Performance (Sentry spans dataset, `gen_ai.chat` token usage; cost = Sentry's estimate)

| Metric | before-1.0.0 | after-2.0.0 | change |
|---|---:|---:|---:|
| Traces (conversations) | 3 | 3 | — |
| **LLM calls** | 41 | 22 | **−46%** |
| **Tokens (in + out)** | 245,280 | 57,825 | **−76%** |
| — input tokens | 242,449 | 54,676 | −77% |
| — cached input tokens (Gemini implicit cache) | 130,909 | 0 | — |
| **Sentry cost (USD)** | $0.0445 | $0.0243 | **−45%** |
| Wall clock (sum of 3 traces) | 261.1 s | 94.8 s | **−64%** |
| Tool calls | 35 | 31 | −11% |
| Error spans | 4 (2 model 503 + 2 http 503) | 3 (1 tool 503 + 1 model 503 + 1 http) | — |
| **Tool error spans** | **0** | **1** (the real outage, retried) | — |

Per invoice (trace `db066713…` before vs `449b8386…` after, both `INV-LAX-88213`):

| | before | after |
|---|---:|---:|
| LLM calls | 18 | 8 |
| Tokens | 111,250 | 25,771 |
| Cost | $0.0187 | $0.0109 |
| Wall clock | 110.9 s | 31.9 s |
| Decision | approve $2,162.50 | dispute $1,835.00 |

> Cost falls less than tokens because Gemini's implicit cache discounted 130,909 of the before run's
> repeated 4.3k-token tool-definition prefix to $0.03/M. After the fix the prompts are small enough that
> there is nothing left to cache. The token and call counts are the honest efficiency measure.

---

## 4. What is instrumented (Sentry Agent Tracing)

Every run is traced end to end (Python, `sentry-sdk==3.1.0`, `GoogleGenAIIntegration`):

```
invoke_agent DockClock                gen_ai.invoke_agent   (one per turn; gen_ai.agent.name = "DockClock")
├── chat gemini-3.5-flash-lite        gen_ai.chat           (auto: model, input/output messages, tool definitions, tokens)
├── execute_tool get_invoice          gen_ai.execute_tool   (name, arguments, result, status, error.type)
├── chat gemini-3.5-flash-lite        gen_ai.chat
├── execute_tool get_container_events gen_ai.execute_tool   ← status=error on the portal 503 …
├── execute_tool get_container_events gen_ai.execute_tool   ← … then the retry succeeds
…
```

- **Conversation id**: `gen_ai.conversation.id` is set on the scope (`conv-88213-before`, `conv-88213-after`, …)
  so both turns of the broker follow-up replay as one conversation in **Explore → Agents → Conversations**.
- **User**: `sentry_sdk.set_user({"id": "ops-mgr-01", "username": "j.kim"})` fills the User column.
- **Tokens and cost**: the Google Gen AI integration attaches `gen_ai.usage.input_tokens` /
  `output_tokens` (plus Gemini cache-read tokens) to each chat span; Sentry computes the per-span cost.
  No custom cost attributes are sent.
- **Tool spans**: `execute_tool.py` wraps each call in `sentry_sdk.start_span(op="gen_ai.execute_tool")`
  with `gen_ai.tool.call.arguments` / `gen_ai.tool.call.result`, sets `status="error"`, `error.type` and
  `sentry.status.message` on failure.
- **Prompt content** is on (`data_collection={"gen_ai": {"inputs": True, "outputs": True}}`) — the audit
  data is synthetic. For real customer data those two keys would be turned off.

---

## 5. Repository layout

```
src/dockclock/
  agent.py         function-calling loop; v1 = 18 tools every call; v2 = staged tool exposure + tool retry
  tool_specs.py    tool registry + descriptions (v2 compact + STAGE_TOOLS)
  tools.py         tool implementations (tariff cache, event feed, decision tools) + span wrapper
  clock.py         KST → Pacific conversion (v2: real conversion)
  billing.py       compute_detention (pure)
  portal.py        carrier portal replay; PortalUnavailable (retryable) on the 503
  store.py         fixture access + decision records (runs/<release>/decisions/)
  tracing.py       Sentry init, conversation scope
  prompts.py       system prompt (v2 trimmed)
  fixtures/        three invoices, appointments, gate notes (Korean, KST), tariffs, 143-event feed, FX, riders
scripts/
  make_fixtures.py build fixtures/*.json
  grade.py         grade decisions against tests/truth.json
  fetch_sentry.py  pull spans from Sentry, summarise per release/trace
  export_demo.py   build demo/data.js from the real Sentry spans
tests/             16 tests: clock, billing, tariff cache, event feed, tool budget, ground truth
runs/              recorded decisions, sessions and scores per release + sentry_summary.json
screenshots/       Sentry UI screenshots used in the write-up (before-*, after-*, compare-*)
demo/              static GitHub Pages trace replay (index.html, app.js, data.js)
```

---

## 6. Run it

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # fill SENTRY_DSN (Sentry → project → Client Keys) and GEMINI_API_KEY

# one audit with a broker follow-up; needs GEMINI_API_KEY, traces to Sentry when SENTRY_DSN is set
PYTHONPATH=src python -m dockclock.cli audit --invoice INV-LAX-88213 --turns 2 --release after-2.0.0

# unit + fixture tests
PYTHONPATH=src python -m unittest discover -s tests -v

# grade what was recorded, and pull the same numbers from Sentry
python scripts/grade.py before-1.0.0 after-2.0.0
SENTRY_AUTH_TOKEN=... python scripts/fetch_sentry.py before-1.0.0 after-2.0.0
SENTRY_AUTH_TOKEN=... python scripts/export_demo.py
```

Replaying the **before** release: `git checkout before-1.0.0 -- src/dockclock` (or use a worktree of tag
`before-1.0.0`); its `SENTRY_RELEASE` is `before-1.0.0`.

The three fixtures and their ground truth live in `tests/truth.json`; `tests/test_dockclock.py` recomputes
each from the raw records (gate note → conversion → detention; event feed → waiver; appointment terminal →
PRE tariff).

---

## 7. Screenshots (Sentry UI, real data)

| File | What it shows |
|---|---|
| `screenshots/before-01-ai-agents-overview.png` | AI Agents Overview, before only: 41 LLM calls, 245,280 tokens, $0.0445, 3 traces |
| `screenshots/before-02-trace-agent-activity.png` | Trace `db066713…` Agent Activity timeline (18 chat calls, 15 tools, every tool span green — one transient model 503 chat span) |
| `screenshots/before-03-tool-convert-to-pacific.png` | `convert_to_pacific` output `2026-12-25T00:10:00-08:00` |
| `screenshots/before-04-tool-container-events-empty.png` | `get_container_events` output `{"ok": true, "count": 0, "events": []}` (66 B, status ok) |
| `screenshots/before-05-tool-tariff-cache-poison.png` | `get_tariff(LGB-LBCT, PRE)` returning `terminal: LAX-WILM, rate_usd: 275` in 0.03 ms |
| `screenshots/before-06-trace-waterfall.png` | Full waterfall of the before trace |
| `screenshots/before-07-conversations-list.png`, `before-08-conversation-transcript.png` | Conversations list + the replay of `conv-88213-before` ("Decision: Approved $2,162.50") |
| `screenshots/after-01-ai-agents-overview.png` | AI Agents Overview filtered to `after-2.0.0`: 22 LLM calls, 57,825 tokens |
| `screenshots/after-02-trace-agent-activity.png` | Trace `449b8386…` timeline: the red `get_container_events` + its retry |
| `screenshots/after-03-tool-container-events-error-503.png` | the error span: `PortalUnavailable: HTTP 503 …` |
| `screenshots/after-04-tool-container-events-retry-output.png` | the retry span's output: 5 of 143 events incl. `EV-8842 waiver: true` |
| `screenshots/after-06-tool-convert-to-pacific.png` | `convert_to_pacific` output `2026-12-24T07:10:00-08:00` |
| `screenshots/after-07-tool-tariff-lgb-pre.png` | `get_tariff(LGB-LBCT, PRE)` → `rate_usd: 185`, `terminal: LGB-LBCT` |
| `screenshots/after-05-conversation-transcript.png` | the replay of `conv-88213-after` (dispute $1,835.00, $142.50 / $0.00 / $185.00) |
| `screenshots/compare-01-trace-table-both-releases.png` | trace table with both releases: 30 s after vs 1.2–1.9 min before |
| `screenshots/compare-02-conversations-list.png` | Conversations list, both releases |

---

## 8. The demo

`demo/` is a static page (no build, no dependencies, no network calls): pick **before** or **after**, and
replay the two real Sentry traces of `INV-LAX-88213` — every span comes from Sentry's spans dataset
(`scripts/export_demo.py`), including the tool arguments, results and error message. Click a span to see
what the model saw.

Published at **https://gongback-lab.github.io/dockclock/**.

---

## Data

The invoices, gate notes, appointments, tariffs and the container-event feed are synthetic fixtures
(`src/dockclock/fixtures/`, built by `scripts/make_fixtures.py`) modelled on a real cross-border drayage
reconciliation. The traces, token counts, costs, conversation replays and screenshots are real telemetry
from the Sentry project `gongback-lab / dockclock`.

MIT License.
