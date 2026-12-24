Every tool span in Sentry was green.

My agent had made 15 tool calls, 18 model calls, and it had just approved a carrier invoice for **$2,162.50** that was wrong by **$1,835.00**. Zero tool errors. No red tool spans. A perfectly reconciled-looking waterfall.

This is the story of **DockClock**, the detention-fee audit agent I built for our Incheon cold-chain dock, the four silent failures Sentry Agent Tracing let me see, and the before/after numbers.

- Live trace replay (no login): **https://gongback-lab.github.io/dockclock/**
- Code: **https://github.com/gongback-lab/dockclock**

---

## What DockClock does

Our Incheon warehouse loads reefer containers overnight. The night crew writes gate notes in Korean, in **KST** — e.g. `12/25(금) 00:10 컨테이너 PCFU 482913-7 게이트 출차 완료`. The US drayage carrier bills us from Long Beach in **Pacific time**, with lines like `Detention — 18.5 hrs @ $95.00`.

Every week the carrier sends invoices and someone has to reconcile them. That "someone" is now an agent:

- **DockClock** (Python 3.12, Google Gen AI SDK, `gemini-3.5-flash-lite`) runs a function-calling loop over five records: the carrier **invoice**, the **appointment** (appointment terminal, gate-open in Pacific time, free minutes), the **night-shift gate note** (KST), the **terminal tariff**, and the carrier's **container event feed** (143 events, including the one that says a chassis-split fee was waived).
- It ends with exactly one recorded decision: **`approve_invoice`**, **`draft_dispute`** (per-line allowed amounts, reasons, total to dispute), or **`escalate_to_human`** (when evidence is missing).
- Every run is traced with **Sentry Agent Tracing** (free Developer plan): `sentry-sdk==3.1.0` with `GoogleGenAIIntegration`. Each model call is a `gen_ai.chat` span (model, messages, tool definitions, token usage); every tool execution is a `gen_ai.execute_tool` span (arguments, result, status); each turn is wrapped in one `gen_ai.invoke_agent` span. A shared `gen_ai.conversation.id` stitches the turns into a Conversation.

The same three invoices were then audited by two releases:

> The invoices, gate notes, appointments, tariffs and the carrier event feed are synthetic fixtures modelled on a real cross-border drayage reconciliation. Everything Sentry recorded — spans, tokens, costs, conversations — is real telemetry from the project `gongback-lab / dockclock`.

| | release | what was different |
|---|---|---|
| Before | `before-1.0.0` | 18 verbose catalogue tools on every call, the raw event feed, a ~460-word prompt, and three bugs |
| After | `after-2.0.0` | staged, compact tools; a compact event projection; the three bugs fixed |

Same model, same fixtures, same three invoices. Only the code changed.

---

## The invoice

`INV-LAX-88213` (Pacific Drayage LLC, container PCFU 482913-7, appointment APT-4471):

| # | code | line | billed |
|---|---|---|---|
| 1 | DET | Detention — 18.5 hrs @ $95.00 | $1,757.50 |
| 2 | CHS | Chassis split — 2 × $65.00 | $130.00 |
| 3 | PRE | Pre-pull — 1 × $275.00 | $275.00 |
| | | **Total** | **$2,162.50** |

The carrier's portal memo says it out loud: *"Driver-app gate-out recorded 2026-12-25 00:10 (device local time, no UTC offset attached)."* The gate note says the truck left at **00:10 KST on Dec 25**, which is **07:10 PST on Dec 24** — a day earlier on the US side of the date line. What the records actually support is:

- **DET $142.50** — gate-out 07:10 PST, gate-open 04:00 PST, 120 min free → 70 min overrun → 1.5 h (30-min increments) × $95
- **CHS $0.00** — the event feed has `EV-8842 CHASSIS_SWAP_WAIVED` (carrier performed the swap, contract rider 4.2)
- **PRE $185.00** — the appointment terminal is **LGB-LBCT** (pre-pull $185), not the LAX-WILM rate ($275)

**Allowed: $327.50. Dispute: $1,835.00.**

---

## Before: 41 model calls, $0.0445, and 0 tool errors

![AI Agents Overview, before-1.0.0](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/before-01-ai-agents-overview.png)

*AI Agents Overview, `before-1.0.0`: 41 LLM calls, 245,280 tokens, $0.0445, 35 tool calls — and 0 tool errors.*

The `INV-LAX-88213` trace (`db066713…`) is an 18-call, 15-tool waterfall. The one red mark is a transient model 503 at the top; every tool span is green. Here is the agent activity timeline:

![Before trace — Agent Activity timeline](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/before-02-trace-agent-activity.png)

*Trace `db066713…` in Explore → Traces → Agent Activity. Every tool span is green — the red chat span at the top is a transient model 503.*

And here is what each of these three spans was quietly telling us.

### Finding 1 — `convert_to_pacific` relabelled the zone instead of converting it

![convert_to_pacific before](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/before-03-tool-convert-to-pacific.png)

*`execute_tool convert_to_pacific`: input `2026-12-25 00:10` (KST) → `pacific_time: 2026-12-25T00:10:00-08:00`.*

The tool parsed the dock's wall-clock reading and stamped `America/Los_Angeles` on it. The digits never moved; the **instant** did — by 17 hours (KST is UTC+9, PST is UTC−8). It just happened to land on the same date the carrier had already put on the invoice, so `compute_detention` produced **18.5 h = $1,757.50** and the line "reconciled".

Span input → output is all it took to see it: `00:10 KST` is `07:10 PST` the previous day. A naive-looking tool result, perfectly consistent with the wrong invoice.

### Finding 2 — a 503 that was swallowed into `{"ok": true, "count": 0, "events": []}`

![get_container_events empty before](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/before-04-tool-container-events-empty.png)

*`execute_tool get_container_events` — status ok, 66 B, `{"ok": true, "container": "PCFU4829137", "count": 0, "events": []}`.*

The carrier portal answered **503** for this container on the first request of the night. The tool caught `PortalUnavailable` and returned an empty list. The span is **green**. The model read "no events → no waiver event exists" and allowed the $130 chassis split.

Look at the difference between those two states in Sentry: a failed request and "the carrier has no records" are indistinguishable. In the trace that cost $130, and it is invisible to every error-rate dashboard.

### Finding 3 — `get_tariff(LGB-LBCT, PRE)` returned the LAX-WILM record (cache hit, 0.03 ms)

![get_tariff cache poison before](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/before-05-tool-tariff-cache-poison.png)

*The call asked for `terminal: "LGB-LBCT", charge_code: "PRE"`; the result says `terminal: "LAX-WILM", rate_usd: 275` — and it came back in 0.03 ms (Result Size 293 B), 91% faster than the 0.35 ms average, because it was a cache hit.*

The tariff cache was keyed by **charge code only**. The agent had looked up LAX-WILM/PRE first (the terminal printed on the invoice line), which cached `$275` under the key `PRE`; the look-up for the appointment terminal `LGB-LBCT` returned the cached LAX record. The model "confirmed" $275 against a tariff that said $275 — because it was the same object.

Sentry's waterfall is what made this one obvious: both `PRE` rows have identical result sizes (293 B) and the slow/fast durations give it away (0.15 ms on the LAX-WILM miss, 0.03 ms on the LGB-LBCT cache hit). The same pattern repeats for `DET` (316 B: 0.89 ms → 0.03 ms) and `CHS` (309 B: 0.16 ms → 0.03 ms), and the Output tab shows a `terminal` that does not match the argument.

### Finding 4 — 4,303 tokens of tool definitions on every call

The tool registry was the platform team's whole catalogue: **18 tools** with the internal catalogue description (purpose, when to use, when not to use, returns, policy). That JSON was **17,212 characters ≈ 4,300 tokens, sent on every single model call**. On this trace: 18 model calls × ~4,300 tokens ≈ **77k of the trace's 111,250 tokens (69%)** was tool schema the model never used.

The event feed made it worse: `get_container_events` returned all 143 events — GPS pings, reefer readings and more — verbatim: 55 kB (~14k tokens) copied into the context for one row (`waiver: true`) that matters.

---

## The clean control: a valid $95 charge, disputed for $1,615

The timezone bug is not biased toward the carrier. `INV-LAX-88240` is a clean invoice: $95 detention + $185 pre-pull = **$280.00**, billed correctly. Its gate note says `22:40 KST` — which the before agent converted to *22:40 PST*, computed 18.0 billable hours, and **disputed a valid $95 line for $1,615**.

`INV-LGB-88311` went the other way: approved at $1,937.50 when $280.00 was allowed (overbilled $1,657.50).

**Before-1.0.0: 0 of 3 invoices correct, 1 of 7 lines, net mis-allowed +$5,107.50.** And 0 tool errors.

---

## How I fixed it

### 1. Convert from the zone it was written in

```python
# before — "localize": the digits don't move, the instant does
pacific = naive.replace(tzinfo=PACIFIC)                          # 2026-12-25T00:10:00-08:00

# after — attach the zone the crew wrote it in, then let the tz database convert
return naive.replace(tzinfo=KST).astimezone(PACIFIC).isoformat() # 2026-12-24T07:10:00-08:00
```

Two tests now pin it: `2026-12-25 00:10 KST → 2026-12-24T07:10:00-08:00` (PST) and `2026-07-01 00:10 KST → 2026-06-30T08:10:00-07:00` (PDT — the tz database handles DST, hand arithmetic does not).

### 2. Let the outage be an error

```python
# before: the 503 never existed
try:
    events = portal.fetch_container_events(container_id)
except portal.PortalUnavailable:
    return {"ok": True, "container": container_id, "count": 0, "events": []}

# after: PortalUnavailable(retryable=True) propagates → span status=error →
#        the harness retries once → result or a visible error for the model
events = portal.fetch_container_events(container_id)
```

The harness retries a `retryable` tool error once. If it still fails, the model receives `{"error": {"type": "PortalUnavailable", "retryable": true, "attempts": 2}}` and the prompt says: *escalate instead of approving on missing evidence*.

**This is what made the after trace look worse at first glance** — and it is the point:

![After trace — error span + retry](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/after-02-trace-agent-activity.png)

*Trace `449b8386…` after the fix: `get_container_events` error (0 B, 0.03 ms) → immediately retried → `1.17 kB · 2.61 ms` ok.*

![After — the 503 error span](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/after-03-tool-container-events-error-503.png)

*The error span now carries the reason: `PortalUnavailable: HTTP 503 Service Unavailable — GET https://portal.pacificdrayage.example/v2/containers/PCFU4829137/events (attempt 1)`.*

![After — retry output](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/after-04-tool-container-events-retry-output.png)

*The retry returns the charge-relevant projection: 5 of 143 events, including `EV-8842`, `charge_code: "CHS"`, `waiver: true`.*

**Our tool error count went from 0 to 1, and that is how we knew the fix worked.** Before, the error rate was 0% because the agent was hiding its own evidence gaps. In the after release the portal 503 is a red span with a retry — and the model got the waiver.

### 3. Key the cache by `(terminal, charge_code)`

```python
# before
key = charge_code
# after
key = (terminal.strip().upper(), charge_code.strip().upper())
```

Now `get_tariff("LGB-LBCT", "PRE")` returns `rate_usd: 185, terminal: "LGB-LBCT"`:

![After — get_tariff LGB-LBCT PRE](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/after-07-tool-tariff-lgb-pre.png)

### 4. Say less: staged tool exposure + a projection of the feed

Same registry, much smaller contract: one line per tool, essential parameters only, and the harness exposes **only the stage the agent is in**:

| stage | tools | definitions |
|---|---:|---:|
| `intake` | 3 — `get_invoice`, `get_appointment`, `get_gate_note` | ~216 tokens |
| `working` | 10 — conversion, tariffs, detention, events, rider, the 3 decision tools, FX | ~1,031 tokens |
| `closing` | 2 — `get_fx_rate`, `convert_currency` | ~127 tokens |

The 18-tool verbose catalogue was ~4,300 tokens **per call**. `get_container_events` now returns only the charge-relevant rows (events with a `charge_code`, a `waiver`, or a gate event) — 5 rows out of 143 — with `total_events: 143` kept for context. The system prompt went from ~460 to ~300 words. And `draft_dispute` now **derives** `dispute_total_usd` from the allowed lines instead of trusting the model's subtraction (one run's model arithmetic slipped by $85).

![After — convert_to_pacific output](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/after-06-tool-convert-to-pacific.png)

*The after trace, same span: `local_time: "2026-12-25 00:10"` (KST) → `pacific_time: "2026-12-24T07:10:00-08:00"`.*

---

## After: how the agent performs

![AI Agents Overview, after-2.0.0](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/after-01-ai-agents-overview.png)

*AI Agents Overview filtered to `after-2.0.0`: 22 LLM calls, 57,825 tokens.*

| Metric (3 traces / 3 invoices) | before-1.0.0 | after-2.0.0 | change |
|---|---:|---:|---:|
| Invoices fully correct | 0 / 3 | **3 / 3** | |
| Lines correct | 1 / 7 | **7 / 7** | |
| **LLM calls** | 41 | 22 | **−46%** |
| **Tokens (in + out)** | 245,280 | 57,825 | **−76%** |
| — input tokens | 242,449 | 54,676 | −77% |
| — cached input tokens (Gemini implicit cache) | 130,909 | 0 | — |
| **Sentry cost (USD)** | $0.0445 | $0.0243 | **−45%** |
| Wall clock, sum of traces | 261.1 s | 94.8 s | **−64%** |
| Tool calls | 35 | 31 | −11% |
| Error spans | 4 (2 model 503 + 2 http 503) | 3 (1 tool 503 + 1 model 503 + 1 http) | — |
| **Tool error spans** | **0** | **1** (the real outage, retried) | — |

Per invoice, the headline one (`INV-LAX-88213`, trace `db066713…` → `449b8386…`):

| | before | after |
|---|---:|---:|
| LLM calls | 18 | 8 |
| Tokens | 111,250 | 25,771 |
| Cost | $0.0187 | $0.0109 |
| Wall clock | 110.9 s | 31.9 s |
| Decision | **approve $2,162.50** ✗ | **dispute $1,835.00, allowed $327.50** ✓ |

![Trace table, both releases](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/compare-01-trace-table-both-releases.png)

*AI Agents Overview — the after traces (top, ~30 s) next to the before traces (bottom, 1.18–1.85 min).*

One honest note on cost: it falls less than tokens (−45% vs −76%) because Gemini's implicit cache was discounting 130,909 of the before run's repeated 4,300-token tool-definition prefix at the cached-input rate. After the fix the prompts are small enough that there is nothing left to cache. **Tokens and calls are the real measure of the waste we removed.**

---

## Demo

**▶ https://gongback-lab.github.io/dockclock/**

A static replay of the two real `INV-LAX-88213` traces — toggle `before` / `after`, click any span to see the exact arguments and result the model saw (tool arguments and results are exported from Sentry's spans dataset by `scripts/export_demo.py`), and see the flagged spans: *"KST 00:10 stamped as PST — 17 h late"*, *"empty list, ok:true — waiver hidden"*, *"asked LGB-LBCT, got LAX-WILM $275 (cache)"* → *"503 surfaced as a red span"*, *"EV-8842 waiver found (5 of 143 events)"*, *"LGB-LBCT $185"*.

No login, no backend. To run the agent itself: clone the repo, `pip install -r requirements.txt`, copy `.env.example` to `.env` (Sentry DSN + a Gemini API key), then:

```bash
PYTHONPATH=src python -m dockclock.cli audit --invoice INV-LAX-88213 --turns 2 --release after-2.0.0
PYTHONPATH=src python -m unittest discover -s tests -v     # 16 tests, incl. ground truth
python scripts/grade.py before-1.0.0 after-2.0.0            # 0/3 → 3/3
```

---

## Bonus

### Conversations: reading the transcript is where it hit me

The second turn of the conversation is the broker follow-up ("Finance needs the number in KRW…"). Sentry's **Conversations** replay shows both turns under one `gen_ai.conversation.id`.

![Before conversation transcript](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/before-08-conversation-transcript.png)

*The `before-1.0.0` conversation replay: "Decision: Approved … The container event feed (get_container_events) shows no waiver event (waiver: true), so the invoiced charge stands per the tariff." It wrote that sentence after receiving `{"count": 0, "events": []}`.*

![After conversation transcript](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/after-05-conversation-transcript.png)

*The `after-2.0.0` replay of the same conversation: dispute $1,835.00 — $142.50 / $0.00 / $185.00, then ₩2,694,698 for the broker.*

The Conversations list also makes the before/after visible at a glance — same three invoice audits, 26–30 s vs 1.0–1.7 min:

![Conversations list, both releases](https://raw.githubusercontent.com/gongback-lab/dockclock/main/screenshots/compare-02-conversations-list.png)

### Broken tool calls

The before release had **0 tool error spans** out of 35 — and two of those calls were "broken" (the 503 swallowed to an empty list, and the cache returning another terminal's tariff). In `after-2.0.0` a broken tool call is a red `gen_ai.execute_tool` span with `error.type = PortalUnavailable`, followed by the retry span. That took the Tool Errors widget from 0 to 1 — the first truthful number it ever showed.

### Wasted tokens

- 18 verbose tool definitions (~4,300 tokens) on every call → 3 / 10 / 2 compact stage tools (216 / 1,031 / 127 tokens)
- 143-event feed verbatim (55 kB) → 5-row charge-relevant projection
- ~460-word prompt → ~300 words
- → 111,250 → 25,771 tokens on the headline trace; 245,280 → 57,825 across the three invoices

---

## What I'd tell the next builder

1. **"Zero tool errors" is not a health metric.** Before the fix, DockClock's error rate was 0% because it caught its own outage and called it an empty list. If a tool can return *"I don't know"* as *"nothing found"*, your dashboard cannot tell the difference.
2. **Read the tool span's arguments and result side by side.** Each of the three bugs was visible in a single span: an output timestamp 17 hours off, a `terminal` in the result that doesn't match the argument, `count: 0` with `ok: true`.
3. **Compare correctness, not just confidence.** The before agent was *fluent* — it produced a tidy audit summary, a KRW figure for the broker and a sentence per line. It was also wrong on 6 of 7 lines.
4. **When the fix is real, your error count may go up.** That's the cost of no longer lying to yourself.
