"""Strict, portable JSON. Never silently ignore a misspelled rule."""

import json
import re
from dataclasses import dataclass, field, fields
from pathlib import Path

DEFAULT_DENIED_PATHS = [
    "**/*.env",
    "**/.env.*",
    "**/*.pem",
    "**/*.key",
    "**/*.p12",
    "**/*.pfx",
    "**/id_rsa",
    "**/id_ed25519",
]


@dataclass
class Policy:
    allowed_paths: list[str] = field(default_factory=list)
    denied_paths: list[str] = field(default_factory=lambda: DEFAULT_DENIED_PATHS.copy())
    max_files: int | None = None
    max_added_lines: int | None = None
    max_deleted_lines: int | None = None
    required_paths: list[str] = field(default_factory=list)
    forbidden_patterns: list[str] = field(default_factory=list)
    require_changelog_when: list[str] = field(default_factory=list)
    changelog_paths: list[str] = field(
        default_factory=lambda: ["CHANGELOG.md", "docs/changelog.md"]
    )
    secret_scan: bool = True
    todo_scan: bool = False
    lockfile_requires_manifest: bool = False
    require_tests_when: list[str] = field(default_factory=list)
    test_paths: list[str] = field(
        default_factory=lambda: [
            "**/tests/**",
            "**/test_*.py",
            "**/*.test.*",
            "**/*.spec.*",
        ]
    )


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate policy key: {key}")
        obj[key] = value
    return obj


def parse_policy(text: str) -> Policy:
    data = json.loads(text, object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    defaults = Policy()
    names = {f.name for f in fields(defaults)}
    for key, value in data.items():
        if key not in names:
            raise ValueError(f"Unknown policy key: {key}")
        default = getattr(defaults, key)
        if isinstance(default, list):
            if not isinstance(value, list) or any(
                not isinstance(v, str) or not v.strip() for v in value
            ):
                raise ValueError(f"{key} must be an array of non-empty strings")
        elif default is None:
            if type(value) is not int or value < 0:
                raise ValueError(f"{key} must be a non-negative integer")
        elif type(value) is not bool:
            raise ValueError(f"{key} must be true or false")
    policy = Policy(**data)
    for pattern in policy.forbidden_patterns:
        try:
            re.compile(pattern)
        except (re.error, OverflowError) as exc:
            raise ValueError(f"Bad forbidden_patterns expression: {exc}") from exc
    return policy


def load_policy(path: Path | None) -> Policy:
    return parse_policy(path.read_text(encoding="utf-8-sig")) if path else Policy()
