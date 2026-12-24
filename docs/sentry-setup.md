# Sentry Agent Tracing setup — what this project uses

Everything below runs on Sentry's **free Developer plan** (one user, no card).

## 1. Project and DSN

1. sentry.io → Create project → **Python** → name it `dockclock`.
2. Copy the DSN (Project Settings → Client Keys (DSN)) into `.env` as `SENTRY_DSN`.
   The DSN is not committed — `.env` is git-ignored and `.env.example` shows the shape.

## 2. SDK init (`src/dockclock/tracing.py`)

```python
import sentry_sdk
from sentry_sdk.integrations.google_genai import GoogleGenAIIntegration

sentry_sdk.init(
    dsn=os.environ["SENTRY_DSN"],
    release=os.environ.get("SENTRY_RELEASE", "dev"),
    environment=os.environ.get("SENTRY_ENVIRONMENT", "production"),
    traces_sample_rate=1.0,
    data_collection={"gen_ai": {"inputs": True, "outputs": True}},   # synthetic data only
    integrations=[GoogleGenAIIntegration()],
)
```

`release` is what splits the two runs in the Agents dashboard: `before-1.0.0` and `after-2.0.0`.

## 3. Spans this project emits

| Span | op / attributes | created by |
|---|---|---|
| `invoke_agent DockClock` | `sentry.op=gen_ai.invoke_agent`, `gen_ai.agent.name=DockClock`, `gen_ai.input.messages`, `gen_ai.output.messages`, turn totals | `agent.Session.ask` |
| `chat gemini-3.5-flash-lite` | `gen_ai.chat` (auto): model, messages, tool definitions, `gen_ai.usage.input_tokens` / `output_tokens` (+ cache-read tokens) | `GoogleGenAIIntegration` |
| `execute_tool <name>` | `gen_ai.execute_tool`, `gen_ai.tool.name`, `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`, `status=error` + `error.type` + `sentry.status.message` on failure | `tools.execute_tool` |

A conversation is a shared `gen_ai.conversation.id` on the scope:

```python
with sentry_sdk.new_scope() as scope:
    scope.set_attribute("gen_ai.conversation.id", "conv-88213-after")
    sentry_sdk.set_user({"id": "ops-mgr-01", "username": "j.kim"})
    ...
```

## 4. Where to look in Sentry

- **Dashboards → AI Agents → Overview**: Agent Runs, LLM calls, Tokens, Estimated Cost, trace table.
- Trace → **Agent Activity** (`AI Spans`): Timeline or Transcript; click a span to see arguments/result.
- **Explore → Agents → Conversations**: replay of a conversation across turns.
- Filter the dashboard by release (`before-1.0.0` / `after-2.0.0`) in the Release selector.

## 5. Pulling the numbers (optional)

`scripts/fetch_sentry.py` reads the spans dataset with a personal token (`event:read`, `org:read`,
`project:read`) and writes `runs/sentry_summary.json`; `scripts/export_demo.py` exports the two
`INV-LAX-88213` traces (with tool arguments/results) to `demo/data.js`.

```bash
export SENTRY_AUTH_TOKEN=...   # never committed
python scripts/fetch_sentry.py before-1.0.0 after-2.0.0
python scripts/export_demo.py
```
