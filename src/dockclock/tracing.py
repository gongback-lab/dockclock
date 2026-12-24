"""Sentry Agent Tracing setup for DockClock.

The Google Gen AI integration records one `gen_ai.chat` span per model call
(model, token usage, input/output messages, tool definitions). The agent loop
records one `gen_ai.invoke_agent` span per run and one `gen_ai.execute_tool`
span per tool execution, and tags every span in a chat session with
`gen_ai.conversation.id` so the run shows up in Sentry → AI → Conversations.
"""

from __future__ import annotations

from contextlib import contextmanager
import json
import os
from typing import Any

import sentry_sdk
from sentry_sdk.integrations.google_genai import GoogleGenAIIntegration

from . import config

AGENT_NAME = "DockClock"
PIPELINE_NAME = "dockclock-detention-audit"


def init_sentry(release: str | None = None, environment: str | None = None) -> bool:
    """Initialise Sentry. Returns False when no DSN is configured."""
    config.load_dotenv()
    dsn = os.environ.get("SENTRY_DSN")
    if not dsn:
        return False
    sentry_sdk.init(
        dsn=dsn,
        release=release or os.environ.get("SENTRY_RELEASE", "dev"),
        environment=environment or os.environ.get("SENTRY_ENVIRONMENT", "production"),
        traces_sample_rate=1.0,
        # Prompt/response content is what makes an agent trace readable, and
        # the audit data is synthetic. Real customer data would need the
        # `gen_ai` data_collection keys turned off.
        data_collection={"gen_ai": {"inputs": True, "outputs": True}},
        integrations=[GoogleGenAIIntegration()],
        default_integrations=True,
    )
    return True


@contextmanager
def conversation_scope(conversation_id: str, user: dict[str, Any] | None = None):
    """Every span created inside belongs to one conversation."""
    with sentry_sdk.new_scope() as scope:
        scope.set_attribute("gen_ai.conversation.id", conversation_id)
        if user:
            sentry_sdk.set_user(user)
        yield scope


def agent_input_messages(text: str) -> str:
    return json.dumps(
        [{"role": "user", "parts": [{"type": "text", "content": text}]}],
        ensure_ascii=False,
    )


def agent_output_messages(text: str) -> str:
    return json.dumps(
        [{"role": "assistant", "parts": [{"type": "text", "content": text}]}],
        ensure_ascii=False,
    )
