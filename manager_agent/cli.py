"""Command-line entry point for the manager inbox agent.

Subcommands walk an item through its lifecycle:

    sweep      pull from all sources and reconcile the store (schedule this)
    list       list tracked items, optionally filtered by state
    show       print one item with its draft
    brief      print the voice brief to feed the drafting (voice) step
    draft      attach a drafted reply (produced via the voice skill)
    submit     move a drafted item to awaiting-review
    approve    a human approves the draft (required before any send)
    send       deliver an approved reply (blocked unless approved)
    snooze     defer an item
    done       mark an item resolved

`send` is the only outbound path and refuses to run without an approval.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from manager_agent import review
from manager_agent.adapters import ADAPTERS
from manager_agent.config import Config, load_config
from manager_agent.models import Item, ItemState, now_ms
from manager_agent.store import TrackingStore, open_store
from manager_agent.sweep import run_sweep
from manager_agent.voice import load_profile, voice_brief


def _store(config: Config) -> TrackingStore:
    Path(config.store_path).parent.mkdir(parents=True, exist_ok=True)
    return open_store(config.store_kind, config.store_path)


def _fmt(item: Item) -> str:
    return (
        f"[{item.state.value:<15}] {item.fingerprint:<28} "
        f"{item.kind:<12} {item.title[:60]}"
    )


def cmd_sweep(args: argparse.Namespace, config: Config) -> int:
    store = _store(config)
    result = run_sweep(store, config, since_ms=args.since)
    print(
        f"swept: seen={result.seen} new={result.new} updated={result.updated}"
    )
    for source, error in result.errors.items():
        print(f"  ! {source}: {error}", file=sys.stderr)
    return 0


def cmd_list(args: argparse.Namespace, config: Config) -> int:
    store = _store(config)
    state = ItemState(args.state) if args.state else None
    for item in store.list(state):
        print(_fmt(item))
    return 0


def cmd_show(args: argparse.Namespace, config: Config) -> int:
    store = _store(config)
    item = store.get(args.fingerprint)
    if item is None:
        print(f"not found: {args.fingerprint}", file=sys.stderr)
        return 1
    print(_fmt(item))
    print(f"url:    {item.url}")
    print(f"author: {item.author}")
    print("--- body ---")
    print(item.body)
    print("--- draft ---")
    print(item.draft or "(none)")
    return 0


def cmd_brief(args: argparse.Namespace, config: Config) -> int:
    profile = load_profile(config.voice_profile_path)
    store = _store(config)
    item = store.get(args.fingerprint)
    print(voice_brief(profile))
    if item is not None:
        print("\n--- respond to ---")
        print(f"{item.kind} from {item.author}: {item.title}")
        print(item.body)
    return 0


def cmd_draft(args: argparse.Namespace, config: Config) -> int:
    store = _store(config)
    text = args.text if args.text is not None else Path(args.file).read_text()
    store.attach_draft(args.fingerprint, text)
    print(f"draft attached to {args.fingerprint}")
    return 0


def cmd_submit(args: argparse.Namespace, config: Config) -> int:
    store = _store(config)
    store.transition(args.fingerprint, ItemState.AWAITING_REVIEW)
    print(f"{args.fingerprint} -> awaiting-review")
    return 0


def cmd_approve(args: argparse.Namespace, config: Config) -> int:
    store = _store(config)
    approver = args.approver or config.default_approver
    if not approver:
        print("an approver must be given (--approver)", file=sys.stderr)
        return 2
    store.approve(args.fingerprint, approver)
    print(f"{args.fingerprint} approved by {approver}")
    return 0


def cmd_send(args: argparse.Namespace, config: Config) -> int:
    store = _store(config)
    item = store.get(args.fingerprint)
    if item is None:
        print(f"not found: {args.fingerprint}", file=sys.stderr)
        return 1
    adapter = ADAPTERS[item.source]()
    try:
        receipt = review.send(store, adapter, args.fingerprint, dry_run=args.dry_run)
    except review.ReviewRequired as exc:
        print(f"blocked: {exc}", file=sys.stderr)
        return 3
    print(receipt)
    return 0


def cmd_snooze(args: argparse.Namespace, config: Config) -> int:
    store = _store(config)
    store.transition(args.fingerprint, ItemState.SNOOZED)
    item = store.get(args.fingerprint)
    assert item is not None
    item.snooze_until_ms = args.until or (now_ms() + 24 * 3600 * 1000)
    store.put(item)
    print(f"{args.fingerprint} snoozed")
    return 0


def cmd_done(args: argparse.Namespace, config: Config) -> int:
    store = _store(config)
    store.transition(args.fingerprint, ItemState.DONE)
    print(f"{args.fingerprint} -> done")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="manager-agent", description=__doc__)
    parser.add_argument("--config", default=None, help="path to manager-agent.toml")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("sweep", help="pull from all sources")
    p.add_argument("--since", type=int, default=0, help="epoch ms lower bound")
    p.set_defaults(func=cmd_sweep)

    p = sub.add_parser("list", help="list tracked items")
    p.add_argument("--state", choices=[s.value for s in ItemState], default=None)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="show one item")
    p.add_argument("fingerprint")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("brief", help="print the voice brief for drafting")
    p.add_argument("fingerprint", nargs="?", default=None)
    p.set_defaults(func=cmd_brief)

    p = sub.add_parser("draft", help="attach a drafted reply")
    p.add_argument("fingerprint")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--text", default=None)
    group.add_argument("--file", default=None)
    p.set_defaults(func=cmd_draft)

    p = sub.add_parser("submit", help="move a drafted item to awaiting-review")
    p.add_argument("fingerprint")
    p.set_defaults(func=cmd_submit)

    p = sub.add_parser("approve", help="approve a draft for sending")
    p.add_argument("fingerprint")
    p.add_argument("--approver", default=None)
    p.set_defaults(func=cmd_approve)

    p = sub.add_parser("send", help="send an approved reply")
    p.add_argument("fingerprint")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_send)

    p = sub.add_parser("snooze", help="defer an item")
    p.add_argument("fingerprint")
    p.add_argument("--until", type=int, default=0, help="epoch ms")
    p.set_defaults(func=cmd_snooze)

    p = sub.add_parser("done", help="mark an item resolved")
    p.add_argument("fingerprint")
    p.set_defaults(func=cmd_done)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = load_config(args.config) if args.config else load_config()
    return args.func(args, config)


if __name__ == "__main__":
    raise SystemExit(main())
