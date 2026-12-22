import json
import unittest

from changescope.cli import render
from changescope.config import Policy, parse_policy
from changescope.models import ChangedFile
from changescope.rules import evaluate, matches


class Rules(unittest.TestCase):
    def codes(self, files, **options):
        return {x.code for x in evaluate(files, Policy(**options)).findings}

    def test_globs(self):
        for path, pattern, want in [
            ("src/sub/x", "src/*", False),
            ("x/a/b.py", "**/*.py", True),
            ("b.py", "**/*.py", True),
            ("x/src/y", "src/**", False),
            ("x/src/y", "**/src/**", True),
            ("src/a", "src/**/a", True),
            ("src/a", "src/?", True),
            ("A", "a", False),
        ]:
            with self.subTest(path=path, pattern=pattern):
                self.assertEqual(matches(path, pattern), want)

    def test_policy_errors(self):
        for text in [
            "null",
            '{"max_files":-1}',
            '{"max_files":true}',
            '{"allowed_paths":"src"}',
            '{"todo_scan":"false"}',
            '{"typo":true}',
            '{"max_files":2,"max_files":5}',
            '{"forbidden_patterns":["("]}',
        ]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_policy(text)

    def test_rename_checks_source(self):
        self.assertEqual(
            self.codes([ChangedFile("src/ok", "ops/.env")], allowed_paths=["src/**"]),
            {"denied-path", "path-outside-scope"},
        )

    def test_task_scope_cannot_expand_policy(self):
        result = evaluate(
            [ChangedFile("lib/a")], Policy(allowed_paths=["src/**"]), only=["lib/**"]
        )
        self.assertFalse(result.passed)

    def test_thresholds(self):
        files = [ChangedFile("a", added_lines=1, deleted_lines=2)]
        self.assertFalse(
            self.codes(files, max_files=1, max_added_lines=1, max_deleted_lines=2)
        )
        self.assertEqual(
            self.codes(files, max_files=0, max_added_lines=0, max_deleted_lines=1),
            {"max-files", "max-added-lines", "max-deleted-lines"},
        )

    def test_required_content(self):
        policy = Policy(
            required_paths=["tests/**"],
            require_tests_when=["src/**"],
            require_changelog_when=["src/**"],
        )
        files = [ChangedFile("src/x"), ChangedFile("tests/a", status="D")]
        self.assertEqual(len(evaluate(files, policy).errors), 3)
        files.extend(
            [
                ChangedFile("tests/b", added_lines=1),
                ChangedFile("CHANGELOG.md", added_lines=2),
            ]
        )
        self.assertTrue(evaluate(files, policy).passed)
        self.assertTrue(evaluate([], policy).passed)

    def test_manifest_must_match_directory(self):
        files = [ChangedFile("js/yarn.lock"), ChangedFile("package.json")]
        self.assertIn(
            "manifest-missing", self.codes(files, lockfile_requires_manifest=True)
        )
        self.assertFalse(
            self.codes(
                files + [ChangedFile("js/package.json")],
                lockfile_requires_manifest=True,
            )
        )

    def test_marker_and_strict(self):
        f = ChangedFile(
            "a", additions=[(1, "// " + "TODO" + ": review"), (2, 'code="todo-added"')]
        )
        p = Policy(todo_scan=True)
        self.assertEqual(len(evaluate([f], p).warnings), 1)
        self.assertFalse(evaluate([f], p, strict=True).passed)

    def test_output_omits_line_contents(self):
        value = "EXAMPLE" * 5
        result = evaluate(
            [ChangedFile("a", additions=[(8, "token = " + value)])],
            Policy(forbidden_patterns=["token"]),
        )
        self.assertEqual(
            [f.code for f in result.findings], ["possible-secret", "forbidden-pattern"]
        )
        for fmt in ("text", "json", "github"):
            self.assertNotIn(value, render(result, fmt))
        self.assertEqual(json.loads(render(result, "json"))["findings"][0]["line"], 8)

    def test_github_fields(self):
        result = evaluate([ChangedFile("a,\n:%")], Policy(allowed_paths=["src/**"]))
        annotation = render(result, "github")
        self.assertIn("file=a%2C%0A%3A%25", annotation)
        self.assertEqual(len(annotation.splitlines()), 2)
