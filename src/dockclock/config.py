"""Runtime configuration for DockClock.

Secrets come from the environment. For local runs a `.env` file in the
repository root is loaded (see `.env.example`). Nothing here prints or logs a
secret value.
"""

from __future__ import annotations

import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
FIXTURES = pathlib.Path(__file__).resolve().parent / "fixtures"
RUNS = ROOT / "runs"


def load_dotenv(path: pathlib.Path | None = None) -> None:
    path = path or (ROOT / ".env")
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def release_tag() -> str:
    return os.environ.get("SENTRY_RELEASE", "dev")


def model_reason() -> str:
    """Model used for reasoning steps (override with DOCKCLOCK_MODEL_REASON)."""
    return os.environ.get("DOCKCLOCK_MODEL_REASON", "gemini-3.5-flash-lite")


def model_extract() -> str:
    """Smaller model for intake/argument-copy steps (override with DOCKCLOCK_MODEL_EXTRACT)."""
    return os.environ.get("DOCKCLOCK_MODEL_EXTRACT", "gemini-3.5-flash-lite")


def run_dir(release: str | None = None) -> pathlib.Path:
    path = RUNS / (release or release_tag())
    path.mkdir(parents=True, exist_ok=True)
    return path


# List prices (USD per 1M tokens) for the models we call, as published on
# OpenRouter's model catalogue on 2026-12-24. Sentry's Models dashboard reads
# its own pricing tables; we send this same number on every span as
# `gen_ai.cost.total_tokens` so the dashboard and the tables in the write-up
# agree exactly.
MODEL_PRICES_USD_PER_MTOK: dict[str, dict[str, float]] = {
    "gemini-3.5-flash": {"input": 1.50, "output": 9.00},
    "gemini-3.5-flash-lite": {"input": 0.30, "output": 2.50},
    "gemini-3-flash-preview": {"input": 0.50, "output": 3.00},
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price = MODEL_PRICES_USD_PER_MTOK.get(model)
    if not price:
        return 0.0
    return round(input_tokens * price["input"] / 1_000_000 + output_tokens * price["output"] / 1_000_000, 6)
