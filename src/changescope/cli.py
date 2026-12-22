from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .config import Policy, load_policy, parse_policy
from .diff import changes, commit, git, repo_root
from .models import ChangedFile, CheckResult
from .rules import evaluate

CONFIG = ".changescope.json"
STARTER = {
    "max_files": 30,
    "max_added_lines": 800,
    "max_deleted_lines": 400,
    "require_tests_when": ["src/**"],
    "todo_scan": True,
}


def escape(value, prop=False):
    value = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return value.replace(":", "%3A").replace(",", "%2C") if prop else value


def safe(value):
    return "".join(c if c.isprintable() else ascii(c)[1:-1] for c in str(value))


def render(result: CheckResult, output: str) -> str:
    if output == "json":
        return json.dumps(
            dict(
                passed=result.passed,
                files=len(result.files),
                added_lines=result.added_lines,
                deleted_lines=result.deleted_lines,
                changes=[
                    {k: v for k, v in vars(f).items() if k != "additions"}
                    for f in result.files
                ],
                findings=[asdict(i) for i in result.findings],
            ),
            indent=2,
        )
    summary = f"ChangeScope {'PASS' if result.passed else 'FAIL'}  {len(result.files)} files  +{result.added_lines} -{result.deleted_lines}  |  {len(result.errors)} errors, {len(result.warnings)} warnings"
    lines = [summary]
    if output == "github":
        for i in result.findings:
            props = ["title=" + escape(i.code, True)]
            if i.path:
                props.append("file=" + escape(i.path, True))
            if i.line:
                props.append("line=" + str(i.line))
            lines.append(
                f"::{i.severity} {','.join(props)}::{escape(i.message + ' ' + (i.hint or ''))}"
            )
    else:
        for f in result.files:
            label = (safe(f.old_path) + " -> " if f.old_path else "") + safe(f.path)
            lines.append(f"  {f.status}  {label}  +{f.added_lines} -{f.deleted_lines}")
        for i in result.findings:
            location = (i.path or "") + (f":{i.line}" if i.line else "")
            lines.append(
                f"  [{i.severity}] {i.code} {safe(location)}  {safe(i.message)}"
            )
            lines.append("    " + safe(i.hint))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="changescope", description="Check the boundaries of a Git change."
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="create a starter policy in the Git root")
    demo = commands.add_parser(
        "demo", help="show a simulated review without reading your files"
    )
    check = commands.add_parser("check", help="review the workspace, index or branch")
    for p in (demo, check):
        p.add_argument("--format", choices=["text", "json", "github"], default="text")
    group = check.add_mutually_exclusive_group()
    group.add_argument(
        "--staged", action="store_true", help="review only staged changes"
    )
    group.add_argument("--base", help="review BASE...HEAD (commits only)")
    group.add_argument(
        "--tracked-only",
        action="store_true",
        help="exclude untracked files from workspace review",
    )
    config = check.add_mutually_exclusive_group()
    config.add_argument("--config", type=Path, help="explicit JSON policy")
    config.add_argument(
        "--policy-ref", help="load the root policy from a trusted commit"
    )
    check.add_argument(
        "--only",
        action="append",
        help="allow a root-relative glob for this task (repeatable)",
    )
    check.add_argument("--strict", action="store_true", help="fail on warnings")
    args = parser.parse_args(argv)
    if args.command == "demo":
        files = [
            ChangedFile("src/nav/menu.ts", added_lines=8, deleted_lines=3),
            ChangedFile("src/billing/tax.ts", added_lines=1, deleted_lines=1),
            ChangedFile("tests/menu.spec.ts", added_lines=15, status="A"),
        ]
        print(
            render(
                evaluate(files, Policy(), only=["src/nav/**", "tests/**"]), args.format
            )
        )
        return 0
    try:
        root = repo_root(Path.cwd())
        default = root / CONFIG
        if args.command == "init":
            with default.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(STARTER, indent=2) + "\n")
            print(f"Created {CONFIG}")
            return 0
        if args.policy_ref is not None:
            ref = commit(root, args.policy_ref)
            policy = parse_policy(
                git(root, "show", ref + ":" + CONFIG).decode("utf-8-sig")
            )
        else:
            policy = load_policy(args.config or (default if default.exists() else None))
        files = changes(
            root, base=args.base, staged=args.staged, tracked_only=args.tracked_only
        )
        result = evaluate(files, policy, args.strict, args.only)
        print(render(result, args.format))
        return 0 if result.passed else 1
    except (OSError, ValueError, RecursionError) as exc:
        print("changescope: " + safe(exc), file=sys.stderr)
        return 2
