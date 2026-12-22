from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ChangedFile:
    path: str
    old_path: str | None = None
    additions: list[tuple[int, str]] = field(default_factory=list)
    added_lines: int = 0
    deleted_lines: int = 0
    binary: bool = False
    status: str = "M"


@dataclass
class Finding:
    code: str
    message: str
    severity: str = "error"
    path: str | None = None
    line: int | None = None
    hint: str | None = None


@dataclass
class CheckResult:
    files: list[ChangedFile] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    added_lines: int = 0
    deleted_lines: int = 0

    @property
    def errors(self) -> list[Finding]:
        return [item for item in self.findings if item.severity == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [item for item in self.findings if item.severity == "warning"]

    @property
    def passed(self) -> bool:
        return not self.errors
