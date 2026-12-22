from __future__ import annotations

import fnmatch
import re
from functools import lru_cache
from pathlib import PurePosixPath

from .config import Policy
from .models import ChangedFile, CheckResult, Finding

CREDENTIAL = re.compile(
    r"""(?i)\b(?:api[_-]?key|secret|token|password)['"]?\s*[:=]\s*['"]?[A-Za-z0-9_./+=-]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|\bAKIA[0-9A-Z]{16}\b"""
)
TASK = re.compile(r"(?i)(?:^|#|//|/\*|<!--)\s*(?:TODO|FIXME|HACK)\b")
MANIFEST = {
    "package-lock.json": "package.json",
    "npm-shrinkwrap.json": "package.json",
    "yarn.lock": "package.json",
    "pnpm-lock.yaml": "package.json",
    "poetry.lock": "pyproject.toml",
    "uv.lock": "pyproject.toml",
    "Pipfile.lock": "Pipfile",
    "Cargo.lock": "Cargo.toml",
    "go.sum": "go.mod",
}


def matches(path: str, pattern: str) -> bool:
    parts, rules = path.split("/"), pattern.split("/")

    @lru_cache(None)
    def visit(i, j):
        if j == len(rules):
            return i == len(parts)
        if rules[j] == "**":
            return visit(i, j + 1) or (i < len(parts) and visit(i + 1, j))
        return (
            i < len(parts)
            and fnmatch.fnmatchcase(parts[i], rules[j])
            and visit(i + 1, j + 1)
        )

    return visit(0, 0)


def any_match(path, patterns):
    return any(matches(path, p) for p in patterns)


def evaluate(
    files: list[ChangedFile],
    policy: Policy,
    strict: bool = False,
    only: list[str] | None = None,
) -> CheckResult:
    result = CheckResult(
        files=files,
        added_lines=sum(f.added_lines for f in files),
        deleted_lines=sum(f.deleted_lines for f in files),
    )

    def report(code, message, hint, path=None, line=None, warning=False):
        result.findings.append(
            Finding(
                code,
                message,
                "warning" if warning and not strict else "error",
                path,
                line,
                hint,
            )
        )

    for label, actual, limit in [
        ("files", len(files), policy.max_files),
        ("added-lines", result.added_lines, policy.max_added_lines),
        ("deleted-lines", result.deleted_lines, policy.max_deleted_lines),
    ]:
        if limit is not None and actual > limit:
            report(
                "max-" + label,
                f"{actual} {label.replace('-', ' ')} exceeds the limit of {limit}",
                "Split unrelated work into a separate commit.",
            )
    touched = set()
    updated = {f.path for f in files if f.status != "D" and f.added_lines > 0}
    forbidden = [re.compile(p) for p in policy.forbidden_patterns]
    for f in files:
        for path in filter(None, [f.old_path, f.path]):
            touched.add(path)
            if any_match(path, policy.denied_paths):
                report(
                    "denied-path",
                    "Protected file changed",
                    "Review the protected path separately.",
                    path,
                )
            if any(
                group and not any_match(path, group)
                for group in [policy.allowed_paths, only]
            ):
                report(
                    "path-outside-scope",
                    "Outside the selected task",
                    "Separate this file or clarify the task boundary.",
                    path,
                )
        if f.binary:
            report(
                "binary",
                "Binary or non-regular file needs manual review",
                "Line checks do not cover this file.",
                f.path,
                warning=True,
            )
        for line, content in f.additions:
            if policy.secret_scan and CREDENTIAL.search(content):
                report(
                    "possible-secret",
                    "Possible credential in added text",
                    "Verify locally and remove any real credential.",
                    f.path,
                    line,
                )
            for index, pattern in enumerate(forbidden, 1):
                if pattern.search(content):
                    report(
                        "forbidden-pattern",
                        f"Matched forbidden pattern #{index}",
                        "Review the added line against the policy.",
                        f.path,
                        line,
                    )
            if policy.todo_scan and TASK.search(content):
                report(
                    "todo-added",
                    "New task marker",
                    "Resolve it or track the follow-up.",
                    f.path,
                    line,
                    True,
                )
    if not files:
        return result
    for rule in policy.required_paths:
        if not any(matches(p, rule) for p in updated):
            report(
                "required-path-missing",
                f"Missing content matching {rule}",
                "Add content in the required path.",
            )
    for triggers, targets, label in [
        (policy.require_changelog_when, policy.changelog_paths, "changelog"),
        (policy.require_tests_when, policy.test_paths, "tests"),
    ]:
        if any(any_match(p, triggers) for p in touched) and not any(
            any_match(p, targets) for p in updated
        ):
            report(
                label + "-missing",
                f"This change requires {label}",
                f"Add content matching one of {', '.join(targets)}.",
            )
    if policy.lockfile_requires_manifest:
        for path in sorted(touched):
            lock = PurePosixPath(path)
            name = MANIFEST.get(lock.name)
            if name and str(lock.with_name(name)) not in touched:
                report(
                    "manifest-missing",
                    f"Lockfile changed without {name}",
                    "Include the matching manifest in this directory.",
                    path,
                )
    return result
