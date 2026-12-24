"""DockClock agent loop (v1.0.0).

A plain function-calling loop over the Google Gen AI SDK. The Sentry Google
Gen AI integration records each `generate_content` call as a `gen_ai.chat`
span; this module wraps the whole turn in one `gen_ai.invoke_agent` span and
records every tool execution as a `gen_ai.execute_tool` span.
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
from .tool_specs import SPECS_BY_NAME_V1, TOOL_SPECS_V1
from .tools import execute_tool, reset_caches

MODEL = "gemini-3.5-flash"
MAX_STEPS = 16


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


def _trace_id(span) -> str:
    raw = getattr(span, "trace_id", None)
    if raw is None:
        return ""
    if isinstance(raw, int):
        return f"{raw:032x}"
    return str(raw)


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
        reset_caches()

    # ------------------------------------------------------------------
    def ask(self, user_text: str) -> TurnResult:
        turn_index = len(self.turns) + 1
        self.contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_text)]))

        gemini_tools = [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name=spec["name"],
                        description=spec["description"],
                        parameters=spec["parameters"],
                    )
                    for spec in TOOL_SPECS_V1
                ]
            )
        ]
        gen_config = types.GenerateContentConfig(
            system_instruction=tracing_system_prompt(),
            temperature=0.0,
            tools=gemini_tools,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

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
                },
            ) as root:
                result = self._loop(gen_config, turn_index, root)
                root.set_attribute("gen_ai.output.messages", tracing.agent_output_messages(result.text[:4000]))
                root.set_attribute("gen_ai.usage.input_tokens", result.input_tokens)
                root.set_attribute("gen_ai.usage.output_tokens", result.output_tokens)
                root.set_attribute("gen_ai.cost.total_tokens", result.cost_usd)
                result.trace_id = _trace_id(root)

        self.turns.append(result)
        return result

    # ------------------------------------------------------------------
    def _loop(self, gen_config: types.GenerateContentConfig, turn_index: int, root) -> TurnResult:
        input_tokens = 0
        output_tokens = 0
        called: list[str] = []
        tool_log: list[dict] = []
        final_text = ""

        for step in range(1, MAX_STEPS + 1):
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
                final_text = "\n".join(text_parts).strip()
                break

            response_parts = []
            for fc in function_calls:
                name = fc.name
                args = dict(fc.args or {})
                called.append(name)
                try:
                    result = execute_tool(name, args, SPECS_BY_NAME_V1)
                    payload = {"result": result}
                    ok = True
                except Exception as exc:  # noqa: BLE001 — reported back to the model
                    payload = {"error": {"type": type(exc).__name__, "message": str(exc)[:400],
                                         "retryable": isinstance(exc, TimeoutError)}}
                    ok = False
                tool_log.append({"step": step, "name": name, "args": args, "ok": ok})
                response_parts.append(types.Part.from_function_response(name=name, response=payload))
            self.contents.append(types.Content(role="user", parts=response_parts))
        else:
            final_text = "(step budget exhausted)"

        cost = config.cost_usd(self.model, input_tokens, output_tokens)
        return TurnResult(turn_index=turn_index, text=final_text, steps=step, tool_calls=called,
                          tool_log=tool_log, input_tokens=input_tokens, output_tokens=output_tokens,
                          cost_usd=cost)


def tracing_system_prompt() -> str:
    from .prompts import SYSTEM_PROMPT

    return SYSTEM_PROMPT
