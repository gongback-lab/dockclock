"""Command line entry point for DockClock.

Examples
--------
    python -m dockclock.cli audit --invoice INV-LAX-88213 --conversation-id conv-88213-before --turns 2
    python -m dockclock.cli audit --invoice INV-LAX-88240 --conversation-id conv-88240-before
"""

from __future__ import annotations

import argparse
import json
import os
import time

import sentry_sdk

from . import config, portal, tools, tracing
from .agent import Session

TURN_1 = (
    "Audit invoice {invoice_id} from Pacific Drayage. Approve it if every line reconciles with our records; "
    "otherwise draft the dispute."
)
TURN_2 = (
    "Finance needs the number in KRW. Convert the amount you would dispute (or approve) at the day's rate "
    "and reply with one sentence I can forward to the broker."
)


def _print_turn(result) -> None:
    print(f"\n── turn {result.turn_index} · {result.steps} steps · in {result.input_tokens:,} tok / "
          f"out {result.output_tokens:,} tok · ${result.cost_usd:.4f} · trace {result.trace_id}")
    print(f"   tools: {', '.join(result.tool_calls)}")
    print("   answer: " + result.text.replace("\n", " ")[:600])


def cmd_audit(args: argparse.Namespace) -> None:
    config.load_dotenv()
    release = args.release or os.environ.get("SENTRY_RELEASE", "before-1.0.0")
    os.environ["SENTRY_RELEASE"] = release
    tracing.init_sentry(release=release)
    portal.reset_portal_state()
    tools.reset_caches()

    conversation_id = args.conversation_id or f"conv-{args.invoice.lower()}-{release}"
    session = Session(conversation_id=conversation_id, release=release,
                      user={"id": "ops-mgr-01", "username": "j.kim"})

    started = time.time()
    turn1 = session.ask(TURN_1.format(invoice_id=args.invoice))
    _print_turn(turn1)

    if args.turns >= 2:
        turn2 = session.ask(TURN_2)
        _print_turn(turn2)

    sentry_sdk.flush(timeout=15)

    decision_path = config.run_dir(release) / "decisions" / f"{args.invoice}.json"
    decision = json.loads(decision_path.read_text(encoding="utf-8")) if decision_path.exists() else None

    record = {
        "conversation_id": conversation_id,
        "release": release,
        "invoice_id": args.invoice,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(started)),
        "turns": [t.__dict__ for t in session.turns],
        "totals": {
            "steps": sum(t.steps for t in session.turns),
            "tool_calls": sum(len(t.tool_calls) for t in session.turns),
            "input_tokens": sum(t.input_tokens for t in session.turns),
            "output_tokens": sum(t.output_tokens for t in session.turns),
            "cost_usd": round(sum(t.cost_usd for t in session.turns), 6),
        },
        "decision": decision,
    }
    sessions_dir = config.run_dir(release) / "sessions"
    sessions_dir.mkdir(parents=True, exist_ok=True)
    session_file = sessions_dir / f"{conversation_id}.json"
    session_file.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\ndecision file: {decision_path}")
    if decision:
        print("decision:", decision.get("decision"),
              "| approved:", decision.get("approved_total_usd"),
              "| disputed:", decision.get("dispute_total_usd"))
    print(f"session record: {session_file}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="dockclock")
    sub = parser.add_subparsers(dest="cmd", required=True)

    audit = sub.add_parser("audit", help="Audit one carrier invoice with the DockClock agent.")
    audit.add_argument("--invoice", required=True, help="Invoice id, e.g. INV-LAX-88213")
    audit.add_argument("--conversation-id", default=None)
    audit.add_argument("--turns", type=int, default=1, choices=[1, 2])
    audit.add_argument("--release", default=None)
    audit.set_defaults(func=cmd_audit)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
