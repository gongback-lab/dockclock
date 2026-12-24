"""DockClock agent loop (v2.0.0 — after the trace review).

Changes from v1.0.0:
- Tool exposure is staged (intake -> evidence -> decide -> closing): the model
  only receives the compact tool definitions of the stage it is in.
- A retryable tool error (PortalUnavailable) is retried once by the harness.
  If it still fails, the model receives an error payload and the prompt tells
  it to escalate rather than approve on missing evidence.
- If the model tries to answer before recording a decision, the harness
  nudges it into the decide stage instead of accepting an unrecorded answer.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field

import sentry_sdk
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from . import config, tracing
from .prompts import SYSTEM_PROMPT
from .tool_specs import DECISION_TOOLS, INTAKE_TOOLS, SPECS_BY_NAME_V2, STAGE_TOOLS, specs_for_stage
from .tools import execute_tool, reset_caches

MAX_STEPS = 18
EVIDENCE_TOOL_NAMES = {"convert_to_pacific", "get_tariff", "compute_detention",
                       "get_container_events", "get_contract_rider"}
NUDGE_DECISION = (
    "You have not recorded a decision yet. Call exactly one of approve_invoice, "
    "draft_dispute or escalate_to_human now."
)


def _trace_id(span) -> str:
    raw = getattr(span, "trace_id", None)
    if raw is None:
        return ""
    if isinstance(raw, int):
        return f"{raw:032x}"
    return str(raw)


def _generate_with_retry(client, *, model, contents, config_):
    """Call generate_content, riding out transient 503/429 capacity errors."""
    delays = [3, 8, 20, 30]
    last_exc: Exception | None = None
    for attempt in range(len(delays) + 1):
        try:
            return client.models.generate_content(model=model, contents=contents, config=config_)
        except (genai_errors.ServerError, genai_errors.APIError) as exc:
            last_exc = exc
            code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
            if code not in (429, 500, 503) or attempt == len(delays):
                raise
            time.sleep(delays[attempt])
    raise last_exc  # pragma: no cover


@dataclass
class TurnResult:
    turn_index: int
    text: str
    steps: int
    tool_calls: list[str] = field(default_factory=list)
    tool_log: list[dict] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    trace_id: str = ""


@dataclass
class Session:
    """One chat session (conversation) across turns."""

    conversation_id: str
    release: str
    user: dict | None = None

    def __post_init__(self) -> None:
        self.client = genai.Client(
            api_key=os.environ["GEMINI_API_KEY"],
            http_options=types.HttpOptions(api_version="v1beta"),
        )
        self.contents: list[types.Content] = []
        self.turns: list[TurnResult] = []
        self.model = config.model_reason()
        self.stage = "intake"
        self.intake_called: set[str] = set()
        self.evidence_calls = 0
        self.decision_recorded = False
        reset_caches()

    # ------------------------------------------------------------------
    def ask(self, user_text: str) -> TurnResult:
        turn_index = len(self.turns) + 1
        self.contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_text)]))

        if turn_index == 1:
            self.stage = "intake"
        elif self.decision_recorded:
            self.stage = "closing"
        else:
            self.stage = "working"

        with tracing.conversation_scope(self.conversation_id, self.user):
            with sentry_sdk.start_span(
                name="invoke_agent DockClock",
                attributes={
                    "sentry.op": "gen_ai.invoke_agent",
                    "gen_ai.operation.name": "invoke_agent",
                    "gen_ai.agent.name": tracing.AGENT_NAME,
                    "gen_ai.pipeline.name": tracing.PIPELINE_NAME,
                    "gen_ai.input.messages": tracing.agent_input_messages(user_text),
                    "dockclock.release": self.release,
                    "dockclock.turn": turn_index,
                    "dockclock.stage_at_start": self.stage,
                },
            ) as root:
                result = self._loop(turn_index, root)
                root.set_attribute("gen_ai.output.messages", tracing.agent_output_messages(result.text[:4000]))
                root.set_attribute("gen_ai.usage.input_tokens", result.input_tokens)
                root.set_attribute("gen_ai.usage.output_tokens", result.output_tokens)
                result.trace_id = _trace_id(root)

        self.turns.append(result)
        return result

    # ------------------------------------------------------------------
    def _gemini_tools(self, stage: str) -> list[types.Tool]:
        return [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name=name,
                        description=spec["description"],
                        parameters=spec["parameters"],
                    )
                    for name, spec in zip(STAGE_TOOLS[stage], specs_for_stage(stage))
                ]
            )
        ]

    def _run_tool(self, name: str, args: dict):
        """Execute a tool; retry once when the error is marked retryable."""
        attempts = 0
        while True:
            attempts += 1
            try:
                result = execute_tool(name, args, SPECS_BY_NAME_V2)
                return {"result": result}, True
            except Exception as exc:  # noqa: BLE001 — reported to the model
                retryable = bool(getattr(exc, "retryable", False))
                if retryable and attempts < 2:
                    time.sleep(0.5)
                    continue
                payload = {"error": {"type": type(exc).__name__, "message": str(exc)[:400],
                                     "retryable": retryable, "attempts": attempts}}
                return payload, False

    def _advance_stage(self, called: list[str]) -> None:
        for name in called:
            if name in INTAKE_TOOLS:
                self.intake_called.add(name)
            if name in DECISION_TOOLS:
                self.decision_recorded = True
            if name in EVIDENCE_TOOL_NAMES:
                self.evidence_calls += 1
        if self.stage == "intake" and INTAKE_TOOLS <= self.intake_called:
            self.stage = "working"

    def _loop(self, turn_index: int, root) -> TurnResult:
        input_tokens = 0
        output_tokens = 0
        called: list[str] = []
        tool_log: list[dict] = []
        final_text = ""
        step = 0

        for step in range(1, MAX_STEPS + 1):
            gen_config = types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.0,
                tools=self._gemini_tools(self.stage),
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            )
            response = _generate_with_retry(
                self.client,
                model=self.model,
                contents=self.contents,
                config_=gen_config,
            )
            usage = response.usage_metadata
            if usage is not None:
                input_tokens += (usage.prompt_token_count or 0) + (usage.tool_use_prompt_token_count or 0)
                output_tokens += (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)

            candidate = response.candidates[0]
            content = candidate.content
            parts = list(content.parts or []) if content is not None else []
            function_calls = [p.function_call for p in parts if getattr(p, "function_call", None)]
            text_parts = [p.text for p in parts if getattr(p, "text", None)]

            self.contents.append(content)

            if not function_calls:
                text = "\n".join(text_parts).strip()
                if not self.decision_recorded and self.stage != "closing":
                    self.contents.append(types.Content(role="user", parts=[types.Part.from_text(text=NUDGE_DECISION)]))
                    continue
                final_text = text
                break

            response_parts = []
            declared = set(STAGE_TOOLS[self.stage])
            for fc in function_calls:
                name = fc.name
                args = dict(fc.args or {})
                called.append(name)
                if name not in declared:
                    payload = {"error": {"type": "ToolNotAvailable", "retryable": False,
                                         "message": f"{name} is not declared in the {self.stage} stage; available: {sorted(declared)}"}}
                    ok = False
                else:
                    payload, ok = self._run_tool(name, args)
                tool_log.append({"step": step, "stage": self.stage, "name": name, "args": args, "ok": ok})
                response_parts.append(types.Part.from_function_response(name=name, response=payload))
            self.contents.append(types.Content(role="user", parts=response_parts))
            self._advance_stage([fc.name for fc in function_calls])
        else:
            final_text = "(step budget exhausted)"

        cost = config.cost_usd(self.model, input_tokens, output_tokens)
        return TurnResult(turn_index=turn_index, text=final_text, steps=step, tool_calls=called,
                          tool_log=tool_log, input_tokens=input_tokens, output_tokens=output_tokens,
                          cost_usd=cost)
