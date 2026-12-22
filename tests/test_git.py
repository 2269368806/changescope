import io
import json
import os
import subprocess
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from changescope.cli import main
from changescope.diff import changes


class Repository(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.root)
        self.git("init", "-q")
        self.git("config", "user.name", "Tester")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *args):
        return (
            subprocess.check_output(["git", *args], stderr=subprocess.PIPE)
            .decode()
            .strip()
        )

    def save(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            code = main(list(args))
        return code, out.getvalue()

    def test_unborn_index(self):
        Path("a").write_bytes(b"one")
        self.git("add", "a")
        self.assertEqual(changes(self.root, staged=True)[0].added_lines, 1)
        self.assertEqual(len(changes(self.root)), 1)

    def test_first_push_multiple_commits(self):
        Path("a").write_bytes(b"1")
        self.save()
        Path("b").write_bytes(b"2")
        self.save()
        self.assertEqual(len(changes(self.root, base="0" * 40)), 2)

    def test_staged_vs_unstaged(self):
        Path("a").write_bytes(b"1\n")
        self.save()
        Path("a").write_bytes(b"1\n2\n")
        self.git("add", "a")
        Path("a").write_bytes(b"1\n2\n3\n")
        self.assertEqual(changes(self.root, staged=True)[0].added_lines, 1)
        self.assertEqual(changes(self.root)[0].added_lines, 2)

    def test_new_ignored_and_binary(self):
        Path(".gitignore").write_bytes(b"private\n")
        self.save()
        Path("private").write_bytes(b"x")
        Path("image").write_bytes(b"\0\1")
        self.assertEqual(changes(self.root, tracked_only=True), [])
        self.assertEqual([f.path for f in changes(self.root)], ["image"])
        self.assertEqual(self.cli("check", "--strict")[0], 1)
        self.git("add", "image")
        self.assertTrue(changes(self.root)[0].binary)

    def test_rename_and_delete(self):
        path = Path("路径 with space.py")
        path.write_bytes(b"data\n")
        Path("other").write_bytes(b"other\n")
        self.save()
        self.git("mv", str(path), "new name.py")
        Path("other").unlink()
        files = changes(self.root)
        self.assertEqual(
            [(f.status, f.old_path) for f in files], [("R", str(path)), ("D", None)]
        )
        self.assertEqual(files[1].deleted_lines, 1)

    def test_hunk_headers_in_text(self):
        path = Path("a")
        path.write_bytes(b"-- before\nkeep\n3\n4")
        base = self.save()
        path.write_bytes(b"++ after\nkeep\n3\nnew")
        self.save()
        path.write_bytes(b"uncommitted")
        f = changes(self.root, base=base)[0]
        self.assertEqual(f.additions, [(1, "++ after"), (4, "new")])
        self.assertEqual(f.deleted_lines, 2)

    def test_pinned_policy(self):
        path = Path(".changescope.json")
        path.write_text('{"max_files":0}')
        base = self.save()
        path.write_text("{}")
        self.save()
        self.assertEqual(self.cli("check", "--base", base, "--policy-ref", base)[0], 1)
        self.assertEqual(self.cli("check", "--base", base)[0], 0)

    def test_subdirectory_and_init(self):
        self.assertEqual(self.cli("init")[0], 0)
        self.assertEqual(self.cli("init")[0], 2)
        self.save()
        Path("src").mkdir()
        os.chdir("src")
        Path("file").write_text("new")
        code, output = self.cli("check", "--format", "json")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(output)["findings"][0]["code"], "tests-missing")

    def test_invalid_base(self):
        self.assertEqual(self.cli("check", "--base", "missing")[0], 2)
