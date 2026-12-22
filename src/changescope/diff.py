"""Read paths from Git's NUL-delimited raw stream, never from a quoted header."""

from __future__ import annotations

import re
import subprocess
from collections import deque
from pathlib import Path

from .models import ChangedFile


def git(cwd: Path, *args: str) -> bytes:
    proc = subprocess.run(
        ["git", *args], check=False, cwd=cwd, capture_output=True, input=b""
    )
    if proc.returncode:
        message = proc.stderr.decode("utf-8", "replace").splitlines()
        raise ValueError(message[0] if message else "Git failed")
    return proc.stdout


def repo_root(path: Path) -> Path:
    return Path(git(path, "rev-parse", "--show-toplevel").decode().rstrip("\n"))


def commit(root: Path, ref: str) -> str:
    if not ref or ref.startswith("-"):
        raise ValueError("Expected a commit or branch")
    return (
        git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
        .decode()
        .strip()
    )


def patch_lines(item: ChangedFile, patch: bytes):
    number = None
    for raw in patch.split(b"\n"):
        if raw.startswith(b"@@ "):
            match = re.match(rb"@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", raw)
            if not match:
                raise ValueError("Invalid Git hunk header")
            number = int(match[1])
        elif number is None:
            if raw.startswith(b"Binary files "):
                item.binary = True
        elif raw.startswith(b"+"):
            item.added_lines += 1
            item.additions.append(
                (number, raw[1:].decode("utf-8", "replace").rstrip("\r"))
            )
            number += 1
        elif raw.startswith(b"-"):
            item.deleted_lines += 1
        elif raw.startswith(b" "):
            number += 1


def parse_git(data: bytes) -> list[ChangedFile]:
    if not data:
        return []
    raw, sep, payload = data.partition(b"\0\0")
    if not sep:
        raise ValueError("Missing Git patch stream")
    entries = iter(raw.split(b"\0"))
    files = []
    try:
        for meta in entries:
            status = chr(meta.split()[-1][0])
            if status not in "AMDRT":
                raise ValueError("Resolve merge conflicts before checking scope")
            name = next(entries).decode()
            old = None
            if status == "R":
                old, name = name, next(entries).decode()
            files.append(ChangedFile(name, old, status=status))
    except (StopIteration, IndexError) as exc:
        raise ValueError("Truncated Git file list") from exc
    patches = deque(re.split(rb"(?m)^diff --git ", payload)[1:])
    # Git represents a change of file type as a deletion plus an addition.
    for item in files:
        count = 2 if item.status == "T" else 1
        if len(patches) < count:
            raise ValueError("Incomplete patch, check Git diff settings")
        for _ in range(count):
            patch_lines(item, patches.popleft())
    if patches:
        raise ValueError("Unexpected extra Git patches")
    return files


def changes(
    root: Path,
    *,
    base: str | None = None,
    staged: bool = False,
    tracked_only: bool = False,
) -> list[ChangedFile]:
    options = [
        "diff",
        "--raw",
        "-z",
        "--patch",
        "--unified=0",
        "--no-color",
        "--no-ext-diff",
        "--no-textconv",
        "--find-renames",
        "--submodule=short",
        "--no-relative",
        "--ignore-submodules=none",
        "--output-indicator-new=+",
        "--output-indicator-old=-",
        "--output-indicator-context= ",
    ]
    if staged:
        options.append("--cached")
    elif base is not None:
        if base in ("0" * 40, "0" * 64):
            empty = git(root, "hash-object", "-t", "tree", "--stdin").decode().strip()
            options += [empty, "HEAD"]
        else:
            options.append(commit(root, base) + "...HEAD")
    else:
        head = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", "HEAD"],
            check=False,
            cwd=root,
            capture_output=True,
        )
        if head.returncode == 0:
            options.append("HEAD")
        elif head.returncode == 1:
            options.append(
                git(root, "hash-object", "-t", "tree", "--stdin").decode().strip()
            )
        else:
            raise ValueError("Cannot resolve HEAD")
    files = parse_git(git(root, *options, "--"))
    if base is None and not staged and not tracked_only:
        for raw in git(root, "ls-files", "--others", "--exclude-standard", "-z").split(
            b"\0"
        ):
            if not raw:
                continue
            path = raw.decode()
            source = root / path
            item = ChangedFile(path, status="?")
            if source.is_symlink() or not source.is_file():
                item.binary = True
            else:
                with source.open("rb") as stream:
                    item.binary = b"\0" in stream.read(8000)
                    if not item.binary:
                        stream.seek(0)
                        for number, line in enumerate(stream, 1):
                            item.additions.append(
                                (
                                    number,
                                    line.rstrip(b"\r\n").decode("utf-8", "replace"),
                                )
                            )
                        item.added_lines = len(item.additions)
            files.append(item)
    return files
