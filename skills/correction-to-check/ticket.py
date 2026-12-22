#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys

KINDS = frozenset({"lint", "type", "test", "hook", "api", "judgment"})
AGENT_WIDE_REPO = "agentconfig"
SLUG_PATTERN = re.compile(r"[^a-z0-9]+")
TITLE_LIMIT = 80


def target_repo(kind: str, repo: str) -> str:
    if kind == "hook":
        return AGENT_WIDE_REPO
    return repo


def slugify(text: str) -> str:
    return SLUG_PATTERN.sub("-", text.lower()).strip("-")


def idempotency_key(repo: str, slug: str) -> str:
    return f"correction-{repo}-{slugify(slug)}"


def ticket_payload(rule: str, kind: str, repo: str, slug: str, correction: str) -> dict[str, object]:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {sorted(KINDS)}, got {kind!r}")
    if kind == "judgment":
        raise ValueError("judgment rules get a memory, not a ticket")
    if not correction.strip():
        raise ValueError("Kevin's correction text is required; file nothing without it")
    target = target_repo(kind, repo)
    title = rule if len(rule) <= TITLE_LIMIT else rule[: TITLE_LIMIT - 1] + "…"
    return {
        "title": title,
        "project": target,
        "labels": ["correction-to-check", "slop-proof"],
        "description": "\n".join(
            [
                f"Rule: {rule}",
                f"Check type: {kind}",
                f"Idempotency key: {idempotency_key(target, slug)}",
                f"Kevin's correction: {correction}",
            ]
        ),
        "idempotency_key": idempotency_key(target, slug),
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Print a correction-to-check ticket payload.")
    parser.add_argument("--repo", required=True)
    parser.add_argument("--kind", required=True, choices=sorted(KINDS))
    parser.add_argument("--slug", required=True)
    parser.add_argument("--rule", required=True)
    parser.add_argument("--correction", required=True)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    payload = ticket_payload(args.rule, args.kind, args.repo, args.slug, args.correction)
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    if args.dry_run:
        print("dry run: nothing filed", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
